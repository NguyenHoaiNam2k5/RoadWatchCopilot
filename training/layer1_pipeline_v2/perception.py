"""Tầng 1 (v2) — bốn model chạy TUẦN TỰ trên cùng một khung hình.

KHÁC v1: nhánh phân vùng dùng **YOLOPv2** thay cho `sem_yolo26s`, và nhánh nhận
diện vật thể của YOLOPv2 bị bỏ vì trùng với `detection_yolo26s`. Xem `yolopv2.py`.

Tuần tự chứ không song song, và đó là chủ ý: trên Jetson chỉ có một GPU, chạy
song song bốn model chỉ làm chúng tranh nhau SM rồi cùng chậm đi. Ngân sách
khung hình trong `LAYER1_MODEL_PLAN.md` mục 5 cũng cộng tuần tự.

Bốn model KHÔNG chạy ở cùng tần số. Chỉ `detection` cần 30 Hz vì nó cấp đầu
vào cho ByteTrack và TTC. Ba model còn lại chạy thưa hơn và tái dùng kết quả
gần nhất — đó chính là cách bảng ngân sách 30.5 ms/frame được tính:

    detection  30 Hz  (mỗi frame)      biển báo    6 Hz  (mỗi 5 frame)
    semantic   15 Hz  (mỗi 2 frame)    chiều sâu  10 Hz  (mỗi 3 frame)

Biển báo mặc định `conf = 0.6` — KHÔNG phải 0.25. Ở 0.25 model bắt lan can
thành `height_limit` và mái nhà tam giác thành `w_roadworks`; hai video độc
lập cho thấy detection đúng nằm ở conf 0.67-0.97, false positive ở 0.26-0.50.
Cảnh báo "giới hạn chiều cao" giả là cảnh báo sai gửi thẳng tới tài xế.
Xem `all_report/README.md` mục 2.3.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import torch

MODULE_DIR = Path(__file__).resolve().parent
REPO_ROOT = MODULE_DIR.parents[1]
LOCAL_WEIGHTS = MODULE_DIR / "weights"

# Nơi mỗi model được TRAIN ra. Bản dùng để chạy nằm ở `weights/` cạnh file này —
# copy thật, không symlink, để cả thư mục tự chứa và bê đi đâu cũng chạy.
_SOURCE = {
    "detection": REPO_ROOT / "training/detection_yolo26s/weights/BEST_detection_bdd7_ep18.pt",
    "signs": REPO_ROOT / "training/head_traffic_signs_yolo26/weights/BEST_signs_vn27_ep21.pt",
    "semantic": REPO_ROOT / "edge_agent/src/Layer1/module_yolopv2/data/weights/yolopv2.pt",
    "depth": REPO_ROOT / "training/report_yolo26/weights/yolo26s-depth.pt",
}

# Ưu tiên bản cục bộ; nếu chưa copy thì quay về nơi train. `*.pt` nằm trong
# .gitignore nên bản cục bộ không theo repo — người clone mới sẽ tự động dùng
# đường dẫn gốc thay vì gặp lỗi thiếu file.
DEFAULT_WEIGHTS = {
    k: (LOCAL_WEIGHTS / v.name if (LOCAL_WEIGHTS / v.name).is_file() else v)
    for k, v in _SOURCE.items()
}

# (imgsz, tần số Hz) — tần số quy ra stride khi biết fps của video.
# semantic hạ xuống 10 Hz (v1 dùng 15): YOLOPv2 tốn 12.21 ms/khung so với 3.91 ms
# của sem_yolo26s. Ở 15 Hz nó một mình ăn ~12.6 ms ngân sách Orin và đẩy tổng
# vượt 33.3 ms. Xem README §"Cái giá của YOLOPv2".
DEFAULT_PROFILE = {
    "detection": (960, 30.0),
    "signs": (960, 6.0),
    "semantic": (640, 10.0),
    "depth": (640, 10.0),
}


@dataclass
class Timing:
    """Latency GPU thuần của một model, chỉ tính trên các frame nó thật sự chạy."""

    samples: list[float] = field(default_factory=list)

    def add(self, ms: float) -> None:
        self.samples.append(ms)

    def stats(self, ran_on: int, total: int) -> dict:
        if not self.samples:
            return {"frames_run": 0}
        a = np.asarray(self.samples)
        mean = float(a.mean())
        return {
            "frames_run": ran_on,
            "duty_cycle_pct": round(ran_on / max(total, 1) * 100, 1),
            "gpu_mean_ms": round(mean, 2),
            "gpu_p50_ms": round(float(np.percentile(a, 50)), 2),
            "gpu_p95_ms": round(float(np.percentile(a, 95)), 2),
            # Chi phí phân bổ đều ra mọi frame — đây mới là con số cộng vào ngân sách.
            "amortised_ms_per_frame": round(mean * ran_on / max(total, 1), 2),
        }


@dataclass
class FramePerception:
    """Đầu ra thô của Tầng 1 cho một khung hình, trước khi đóng gói theo contract."""

    boxes: list[tuple[str, float, list[float]]]   # (class_name, conf, [x1,y1,x2,y2])
    signs: list[tuple[str, float, list[float]]]
    mask: np.ndarray | None
    depth: np.ndarray | None
    fresh: dict[str, bool]                        # model nào vừa chạy ở frame này


class Layer1Perception:
    """Bốn model, một lượt gọi mỗi khung hình."""

    def __init__(self, weights: dict[str, Path], profile: dict[str, tuple[int, float]],
                 src_fps: float, device: str = "0", conf_det: float = 0.25,
                 conf_sign: float = 0.6, fp16: bool = True) -> None:
        from ultralytics import YOLO

        self.models = {}
        self.strides: dict[str, int] = {}

        # profile có thể bỏ hẳn một model (tần số None) — dùng cho phương án
        # loại yolo26s-depth khỏi đường chạy real-time, xem LAYER1_MODEL_PLAN §1.
        weights = {k: v for k, v in weights.items() if profile.get(k) is not None}
        self.timing = {k: Timing() for k in weights}
        self.ran = dict.fromkeys(weights, 0)
        self.imgsz = {k: profile[k][0] for k in weights}
        for key, path in weights.items():
            if not Path(path).is_file():
                raise FileNotFoundError(f"Không thấy weights '{key}': {path}")
            if key == "semantic":
                # YOLOPv2 là TorchScript, không phải model Ultralytics.
                from yolopv2 import YolopV2Seg
                self.models[key] = YolopV2Seg(str(path), device=f"cuda:{device}"
                                              if device.isdigit() else device,
                                              fp16=fp16, imgsz=profile[key][0])
            else:
                self.models[key] = YOLO(str(path))
            hz = profile[key][1]
            # stride 1 = chạy mọi frame. Video 30 fps + model 10 Hz -> stride 3.
            self.strides[key] = max(1, round(src_fps / hz)) if hz > 0 else 1

        q = {"quantize": 16} if fp16 else {}
        all_kw = {
            "detection": {"imgsz": self.imgsz.get("detection"), "conf": conf_det, "device": device,
                          "verbose": False, **q},
            "signs": {"imgsz": self.imgsz.get("signs"), "conf": conf_sign, "device": device,
                      "verbose": False, **q},
            "semantic": {"task": "semantic", "imgsz": self.imgsz.get("semantic"), "device": device,
                         "verbose": False, **q},
            "depth": {"imgsz": self.imgsz.get("depth"), "device": device, "verbose": False, **q},
        }
        self.kw = {k: v for k, v in all_kw.items() if k in self.models}
        self.names = {k: (m.names if isinstance(m.names, dict) else dict(enumerate(m.names)))
                      for k, m in self.models.items() if hasattr(m, "names")}
        self._cache: dict[str, object] = {"signs": [], "semantic": None, "depth": None}

    # ── tiện ích ────────────────────────────────────────────────────────────
    def warmup(self, frame: np.ndarray, n: int = 10) -> None:
        """Nạp nhân CUDA + cuDNN autotune trước khi đo, nếu không p95 sẽ lệch."""
        for key, model in self.models.items():
            for _ in range(n):
                model(frame) if key == "semantic" else model.predict(frame, **self.kw[key])
        torch.cuda.synchronize()

    def _timed(self, key: str, frame: np.ndarray):
        torch.cuda.synchronize()
        t0 = time.perf_counter()
        model = self.models[key]
        # YOLOPv2 gọi thẳng, không qua API predict của Ultralytics.
        result = model(frame) if key == "semantic" else model.predict(frame, **self.kw[key])[0]
        torch.cuda.synchronize()
        self.timing[key].add((time.perf_counter() - t0) * 1000)
        self.ran[key] += 1
        return result

    @staticmethod
    def _to_numpy(obj) -> np.ndarray:
        data = obj.data
        return data.cpu().numpy() if hasattr(data, "cpu") else np.asarray(data)

    def _detections(self, result, names: dict) -> list[tuple[str, float, list[float]]]:
        boxes = result.boxes
        if boxes is None or len(boxes) == 0:
            return []
        xyxy = boxes.xyxy.cpu().numpy()
        conf = boxes.conf.cpu().numpy()
        cls = boxes.cls.cpu().numpy().astype(int)
        return [(names[int(c)], float(p), [round(float(v), 1) for v in b])
                for b, p, c in zip(xyxy, conf, cls)]

    # ── một khung hình ──────────────────────────────────────────────────────
    def __call__(self, frame: np.ndarray, idx: int) -> FramePerception:
        """Chạy đúng thứ tự Tầng 1: detect → biển báo → semantic → chiều sâu."""
        fresh = {k: (idx % self.strides[k] == 0) if k in self.strides else False
                 for k in ("detection", "signs", "semantic", "depth")}

        boxes = self._detections(self._timed("detection", frame), self.names["detection"]) \
            if fresh["detection"] else []

        if fresh["signs"]:
            self._cache["signs"] = self._detections(self._timed("signs", frame), self.names["signs"])
        if fresh["semantic"]:
            # YOLOPv2 trả thẳng mặt nạ uint8 đã gộp về không gian nhãn của
            # sem_yolo26s (0 nền / 1 chạy được / 3 vạch kẻ) — xem yolopv2.py.
            self._cache["semantic"] = self._timed("semantic", frame)
        if fresh["depth"]:
            self._cache["depth"] = np.squeeze(
                self._to_numpy(self._timed("depth", frame).depth)).astype(np.float32)

        return FramePerception(
            boxes=boxes,
            signs=list(self._cache["signs"]),
            mask=self._cache["semantic"],
            depth=self._cache["depth"],
            fresh=fresh,
        )

    def report(self, total_frames: int) -> dict:
        return {k: self.timing[k].stats(self.ran[k], total_frames) for k in self.models}
