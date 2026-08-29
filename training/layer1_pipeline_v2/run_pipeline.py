"""Tầng 1 hợp nhất (v2) — 1 video vào, `Layer1_PerceptionOutput` + video vẽ ra.

KHÁC v1: nhánh phân vùng làn/vùng chạy được dùng **YOLOPv2** thay `sem_yolo26s`.
Nhánh nhận diện vật thể của YOLOPv2 bị bỏ vì trùng `detection_yolo26s`.

Gộp bốn model đã train thành đúng một Tầng 1 như mô tả trong `docs/ARCHITECTURE.md`:

    video ──> detection_yolo26s   30 Hz ─┐
          ──> sign_traffic_yolo26s 6 Hz ─┤
          ──> sem_yolo26s         15 Hz ─┼──> Layer1_PerceptionOutput (JSONL)
          ──> yolo26s-depth       10 Hz ─┘    + video annotated (mask, lane, bbox)

Phạm vi dừng ở TẦNG 1. Không có ByteTrack, không TTC, không ma trận quyết định —
đó là Tầng 2/3, và Tầng 2 còn cần hiệu chuẩn intrinsics camera chưa làm. Xuất
`Layer2_KinematicsOutput` lúc này là bịa số, xem `AWS_EC2_TRAINING_LOG.md` phần E.

    /usr/bin/python3.14 run_pipeline.py --source ../../data/test/test_video3.mp4 --frames 900
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import time
from pathlib import Path

import cv2
import numpy as np
import torch

import lanes as lane_lib
import render
import scene as scene_lib
import sign_ocr as ocr_lib
import tracking as track_lib
from perception import DEFAULT_WEIGHTS, REPO_ROOT, Layer1Perception

MODULE_DIR = Path(__file__).resolve().parent
# Trong Docker chỉ có thư mục này, không có cả repo — nên tìm bản copy cạnh
# file trước, rồi mới tới vị trí gốc trong repo.
_LOCAL_CONTRACTS = MODULE_DIR / "contracts.py"
CONTRACTS_PY = (_LOCAL_CONTRACTS if _LOCAL_CONTRACTS.is_file()
                else REPO_ROOT / "edge_agent/src/contracts.py")
OUT_WIDTH = 1280
WARMUP = 10
# Hệ số quy đổi RTX 3060 (FP16) -> Jetson Orin NX (INT8), theo all_report/README.md
# mục 3. NGOẠI SUY TỪ SPEC, chưa đo trên Orin thật.
ORIN_FACTOR = 2.06
LAYER23_CPU_MS = 3.0   # ngân sách ByteTrack + TTC + Tầng 3, cũng theo tài liệu trên


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--source", type=Path, default=REPO_ROOT / "data/test/test_video3.mp4")
    p.add_argument("--frames", type=int, default=900)
    p.add_argument("--start-frame", type=int, default=900,
                   help="test_video3: đèn giao thông nằm chủ yếu ở frame 900-1800")
    p.add_argument("--outdir", type=Path, default=MODULE_DIR / "outputs")
    p.add_argument("--name", default=None, help="tiền tố file đầu ra (mặc định: tên video)")
    p.add_argument("--device", default="0")

    # 0.10, KHÔNG phải 0.25. Có tracker rồi thì hạ ngưỡng mới đúng: lọc theo
    # THỜI GIAN tốt hơn lọc theo NGƯỠNG vì nó không hy sinh vật ở xa — mà xe ở
    # xa đúng là thứ TTC cần thấy sớm nhất. Tracker mới là chỗ quyết định cái gì
    # được hiển thị (`--track-high`), không phải detector.
    p.add_argument("--conf-det", type=float, default=None,
                   help="mặc định 0.10 khi có tracker, 0.25 khi --no-track")
    p.add_argument("--no-ocr", action="store_true",
                   help="tắt đọc số trên biển báo (PP-OCRv3)")
    p.add_argument("--ocr-min-px", type=int, default=20,
                   help="bỏ qua biển nhỏ hơn ngưỡng này; dưới 24px chỉ đọc đúng 53%%")
    p.add_argument("--ocr-max-reads", type=int, default=20,
                   help="số lần đọc tối đa cho MỘT track biển báo")
    p.add_argument("--no-track", action="store_true",
                   help="tắt Tầng 2 (ByteTrack) — chỉ để so sánh nhấp nháy")
    p.add_argument("--track-high", type=float, default=0.45, help="ngưỡng SINH track mới")
    p.add_argument("--track-low", type=float, default=0.10, help="ngưỡng NUÔI track đã có")
    # 15, KHÔNG phải 30 (mặc định ByteTrack). Đo được: max_age 8/15/30 cho số
    # track gần như y hệt (73/73/70) và 0% track sống <=3 khung ở CẢ BA — tức
    # chống nhấp nháy đã xong ở mọi mức. Cái max_age mua thêm gần như toàn là
    # thời gian COASTING (19.8% -> 27.8% -> 39.2% số hộp là Kalman đoán). Trong
    # ADAS, một hộp ma trụ lại 1 giây có thể kích FCW giả.
    p.add_argument("--track-max-age", type=int, default=15,
                   help="số khung tiếp tục dự đoán khi mất dấu (15 = 0.5 giây @30fps)")
    # 3 chứ không 2: loại 11/73 track chỉ sống 1-2 khung (nhiễu). Cái giá là trễ
    # 100ms trước khi báo vật thể mới — chấp nhận được để đổi lấy bớt báo động giả.
    p.add_argument("--track-min-hits", type=int, default=3,
                   help="số khung phải thấy trước khi hiển thị")
    p.add_argument("--conf-sign", type=float, default=0.6,
                   help="0.6 là ngưỡng đã kiểm chứng; 0.25 sinh cảnh báo sai nguy hiểm")
    p.add_argument("--imgsz-det", type=int, default=960)
    p.add_argument("--imgsz-sign", type=int, default=960)
    # 480, không phải 640: YOLOPv2 @640 tốn 11.8 ms, @480 còn 9.7 ms, @384 còn
    # 6.3 ms, mà tỉ lệ pixel drivable/vạch kẻ gần như không đổi. 480 là điểm cân
    # bằng lọt ngân sách Orin mà chưa mất chi tiết vạch kẻ.
    p.add_argument("--imgsz-sem", type=int, default=480)
    p.add_argument("--imgsz-depth", type=int, default=640)
    p.add_argument("--hz-det", type=float, default=30.0)
    p.add_argument("--hz-sign", type=float, default=6.0)
    # 10 Hz, không phải 15 như v1: YOLOPv2 tốn 12.21 ms/khung (sem_yolo26s 3.91).
    # Ở 15 Hz nó một mình ăn ~12.6 ms ngân sách Orin -> tổng vượt 33.3 ms.
    p.add_argument("--hz-sem", type=float, default=10.0)
    p.add_argument("--hz-depth", type=float, default=10.0)
    p.add_argument("--depth-source", choices=["model", "geometry"], default="model",
                   help="geometry = BỎ HẲN yolo26s-depth khỏi đường chạy, dùng công thức "
                        "hình học. Đây là phương án LAYER1_MODEL_PLAN §1 khuyến nghị, và "
                        "là cách lấy lại headroom để chạy semantic ở 30 Hz.")
    p.add_argument("--every-frame", action="store_true",
                   help="bỏ lịch tần số, chạy cả 4 model trên mọi frame (chậm hơn)")
    p.add_argument("--fp32", action="store_true", help="tắt FP16")

    # Intrinsics cho công thức chiều sâu hình học. CHƯA HIỆU CHUẨN — xem README.
    p.add_argument("--cam-height", type=float, default=1.30, help="chiều cao camera (m)")
    p.add_argument("--fov-v", type=float, default=55.0, help="góc mở dọc (độ)")
    p.add_argument("--max-depth-m", type=float, default=80.0,
                   help="xa hơn ngưỡng này thì depth hình học trả 0.0 = không biết")
    p.add_argument("--horizon-y", type=float, default=None,
                   help="ép đường chân trời (px); mặc định suy từ điểm tụ hai biên làn")

    p.add_argument("--weather", choices=["clear", "rainy", "foggy"], default=None,
                   help="ép giá trị; heuristic không nhận ra mưa")
    p.add_argument("--lighting", choices=["day", "night", "twilight"], default=None)
    p.add_argument("--no-video", action="store_true", help="chỉ xuất JSONL + báo cáo")
    p.add_argument("--no-validate", action="store_true", help="bỏ kiểm tra pydantic")
    return p.parse_args()


# ── chiều sâu ───────────────────────────────────────────────────────────────
def sample_depth(depth: np.ndarray, box: list[float], frac: float = 0.3) -> float:
    """Lấy chiều sâu ở MÉP DƯỚI-GIỮA bbox — chỗ vật thể chạm mặt đường.

    Lấy trung vị chứ không trung bình: một mảng trời hay nhà lọt vào trong bbox
    (rất hay xảy ra với xe máy, người) đủ để kéo lệch trung bình vài chục mét.
    """
    h, w = depth.shape[:2]
    x1, y1, x2, y2 = box
    bw, bh = max(x2 - x1, 1.0), max(y2 - y1, 1.0)
    cx = (x1 + x2) / 2.0
    px1, px2 = int(max(0, cx - bw * frac / 2)), int(min(w, cx + bw * frac / 2))
    py2 = int(min(h, y2))
    py1 = int(max(0, py2 - max(3.0, bh * frac)))
    patch = depth[py1:py2, px1:px2]
    if patch.size == 0:
        return 0.0
    value = float(np.nanmedian(patch))
    return max(value, 0.0) if np.isfinite(value) else 0.0


def geometric_depth(box: list[float], horizon_y: float, f_y: float, cam_h: float,
                    max_m: float = 80.0) -> float:
    """Z ≈ f_y · H_camera / (y_đáy − y_chân_trời) — giả định mặt đường phẳng.

    Đây là nguồn chiều sâu mà `LAYER1_MODEL_PLAN.md` mục 1 chỉ định cho TTC,
    vì `calibrate()` của model depth chỉ khớp log-affine TOÀN CỤC chứ không cho
    độ chính xác mét theo từng pixel. Ở đây nó vẫn là ĐỐI CHỨNG, không phải
    nguồn chính, vì intrinsics camera chưa được hiệu chuẩn thật.
    """
    dy = box[3] - horizon_y
    if dy <= 1.0:
        return 0.0
    z = f_y * cam_h / dy
    # Công thức này phân kỳ ở đường chân trời: vật thể có đáy cách chân trời 1-2
    # pixel cho ra hàng trăm mét, và một pixel sai số ở đó đổi kết quả gấp đôi.
    # Quá `max_m` thì trả 0.0 = "không biết", KHÔNG trả một con số bịa. Ngoài
    # tầm đó vật thể cũng không còn liên quan tới TTC.
    return round(z, 2) if z <= max_m else 0.0


def load_contract_model():
    """Nạp `Layer1_PerceptionOutput` từ edge_agent nếu có pydantic.

    Nạp thẳng theo đường dẫn file thay vì thêm `edge_agent/` vào sys.path — gói
    đó tên là `src`, đụng tên là chuyện sớm muộn.
    """
    if importlib.util.find_spec("pydantic") is None or not CONTRACTS_PY.is_file():
        return None
    try:
        spec = importlib.util.spec_from_file_location("rw_contracts", CONTRACTS_PY)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module.Layer1_PerceptionOutput
    except Exception as exc:  # pragma: no cover - môi trường thiếu gói
        print(f"[cảnh báo] không nạp được contracts.py: {exc}")
        return None


def main() -> None:
    args = parse_args()
    args.outdir.mkdir(parents=True, exist_ok=True)
    name = args.name or args.source.stem

    cap = cv2.VideoCapture(str(args.source))
    if not cap.isOpened():
        raise RuntimeError(f"Không mở được video: {args.source}")
    src_fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    src_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    src_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    out_h = int(OUT_WIDTH * src_h / src_w)

    profile = {
        "detection": (args.imgsz_det, 0.0 if args.every_frame else args.hz_det),
        "signs": (args.imgsz_sign, 0.0 if args.every_frame else args.hz_sign),
        "semantic": (args.imgsz_sem, 0.0 if args.every_frame else args.hz_sem),
        "depth": (args.imgsz_depth, 0.0 if args.every_frame else args.hz_depth),
    }
    if args.depth_source == "geometry":
        profile["depth"] = None
    if args.every_frame:
        profile = {k: (v[0], src_fps) if v is not None else None for k, v in profile.items()}

    if args.conf_det is None:
        args.conf_det = 0.25 if args.no_track else 0.10
    layer1 = Layer1Perception(DEFAULT_WEIGHTS, profile, src_fps, device=args.device,
                              conf_det=args.conf_det, conf_sign=args.conf_sign,
                              fp16=not args.fp32)
    # Chỉ bám vết phương tiện/người/đèn. KHÔNG bám biển báo: biển đứng yên so với
    # thế giới, và ngưỡng của nó là 0.6 vì false positive ở đó đi thẳng tới tài xế.
    tracker = None if args.no_track else track_lib.ByteTracker(
        high_thresh=args.track_high, low_thresh=args.track_low,
        min_hits=args.track_min_hits, max_age=args.track_max_age)
    # Biển báo có tracker RIÊNG. Nó chạy 6 Hz nên vật dịch xa hơn nhiều giữa hai
    # lần thấy -> ngưỡng ghép IoU phải lỏng hơn. Và biển KHÔNG đi vào ByteTrack
    # của phương tiện: ngưỡng conf của hai bên khác nhau (0.6 vs 0.10).
    sign_tracker = None if args.no_ocr else track_lib.ByteTracker(
        high_thresh=args.conf_sign, low_thresh=args.conf_sign,
        match_high=0.15, match_low=0.15, min_hits=1, max_age=8)
    sign_ocr = None if args.no_ocr else ocr_lib.SignOcr(min_box_px=args.ocr_min_px)
    voter = ocr_lib.ValueVoter()
    cached_signs: list = []
    reads_per_track: dict[int, int] = {}
    best_w_per_track: dict[int, float] = {}
    smoother = scene_lib.SceneSmoother()
    # Làn có trạng thái qua các khung hình: seed tâm làn, giữ tạm khi mất, làm
    # mượt. Đo được: 30.7% -> 45.7% số khung có làn dùng được, và bề rộng ước
    # lượng siết từ [3.3, 13.6]m về [3.4, 4.9]m. Xem README.md.
    lane_tracker = lane_lib.LaneTracker(cam_height=args.cam_height)
    contract = None if args.no_validate else load_contract_model()

    # f_y từ góc mở dọc giả định. KHÔNG phải hiệu chuẩn thật.
    f_y = (src_h / 2.0) / np.tan(np.radians(args.fov_v) / 2.0)

    ok, first = cap.read()
    if not ok:
        raise RuntimeError("Video rỗng")
    layer1.warmup(first, WARMUP)
    cap.set(cv2.CAP_PROP_POS_FRAMES, args.start_frame)

    writer = None
    if not args.no_video:
        writer = cv2.VideoWriter(str(args.outdir / f"{name}_layer1.mp4"),
                                 cv2.VideoWriter_fourcc(*"mp4v"), src_fps, (OUT_WIDTH, out_h))

    jsonl_path = args.outdir / f"{name}_layer1.jsonl"
    class_totals: dict[str, int] = {}
    lane_source_totals: dict[str, int] = {}
    frames_with_lanes = 0
    horizons: list[float] = []
    lane_rejects: dict[str, int] = {}
    lane_widths: list[float] = []
    lane_held = 0
    lane_measured = 0
    sem_frames = 0
    lane_out: dict | None = None
    n_coasted = 0
    n_tracked = 0
    track_ms: list[float] = []
    depth_deltas: list[float] = []
    gpu_ms_per_frame: list[float] = []
    validated = 0
    validation_errors: list[str] = []

    processed = 0
    t_pipeline = time.perf_counter()
    with open(jsonl_path, "w") as jl:
        while processed < args.frames:
            ok, frame = cap.read()
            if not ok:
                break
            frame_id = args.start_frame + processed
            t_gpu0 = time.perf_counter()
            p = layer1(frame, processed)
            gpu_ms_per_frame.append((time.perf_counter() - t_gpu0) * 1000)

            # Chỉ chạy tracker khi mặt nạ MỚI. Semantic chạy 15 Hz nên nếu gọi
            # trên mặt nạ cũ, tracker sẽ đếm hai lần cùng một quan sát và bộ đếm
            # "giữ tạm" mất hết ý nghĩa.
            if p.fresh["semantic"] and p.mask is not None:
                lane_out = lane_tracker.update(p.mask)
            elif lane_out is None:
                lane_out = {"left_lane": [], "right_lane": [], "sources": {},
                            "n_bands_hit": 0, "vanishing_y": None, "width_m": None,
                            "marking_frac": 0.0, "held": False, "hold_age": 0,
                            "horizon": src_h * 0.5, "reject": "chua co mask"}
            horizon = (args.horizon_y if args.horizon_y is not None
                       else lane_out.get("horizon", src_h * 0.5))
            horizons.append(horizon)
            if lane_out["left_lane"] and lane_out["right_lane"]:
                frames_with_lanes += 1
            # Thống kê chất lượng CHỈ đếm trên khung semantic mới chạy: khung
            # tái dùng mặt nạ cũ không phải một quan sát độc lập, đếm vào là
            # thổi phồng mọi con số lên đúng bằng stride.
            if p.fresh["semantic"]:
                if lane_out.get("width_m"):
                    lane_widths.append(lane_out["width_m"])
                if lane_out.get("reject"):
                    lane_rejects[lane_out["reject"]] = lane_rejects.get(lane_out["reject"], 0) + 1
                for src, n in lane_out["sources"].items():
                    lane_source_totals[src] = lane_source_totals.get(src, 0) + n
                sem_frames += 1
            # Độ phủ thì tính trên MỌI khung hình: Tầng 2 hỏi "khung này có làn
            # không", không quan tâm làn đến từ lần chạy semantic nào.
            if lane_out["left_lane"]:
                if lane_out.get("held"):
                    lane_held += 1
                else:
                    lane_measured += 1

            # Tầng 2 chạy TRƯỚC khi lắp contract: track thay thế detection thô,
            # nên depth và mọi thứ phía sau đều tính trên hộp đã làm mượt.
            if tracker is not None:
                t_trk = time.perf_counter()
                tracked = tracker.update(p.boxes)
                track_ms.append((time.perf_counter() - t_trk) * 1000)
                road = [(t["class_name"], t["confidence"], t["bbox"], t) for t in tracked]
                n_coasted += sum(1 for t in tracked if t["coasted"])
                n_tracked += len(tracked)
            else:
                road = [(c, p_, b, None) for c, p_, b in p.boxes]
            # ── Đọc số trên biển báo ─────────────────────────────────────
            # Chỉ chạy trên khung có kết quả biển MỚI (6 Hz), và chỉ cho các
            # class mang số. OCR tốn ~183 ms/lần trên CPU nên không thể gọi bừa.
            if sign_ocr is not None and p.fresh["signs"]:
                st = sign_tracker.update(p.signs)
                signs = []
                for t in st:
                    tid, cname, box = t["track_id"], t["class_name"], t["bbox"]
                    w = box[2] - box[0]
                    n_read = reads_per_track.get(tid, 0)
                    # Đọc CHO ĐẾN KHI có phiếu đủ mạnh, rồi dừng. Bản trước chỉ
                    # đọc lại khi biển to lên 1.1x — sai hướng: đo được tỉ lệ đọc
                    # thành công mỗi khung trên biển 25-30px tối chỉ ~25%, nên
                    # phải đọc NHIỀU hơn chứ không phải ít hơn. Một lần đọc hợp lệ
                    # là đủ (trọng số = điểm x bề rộng >= 12), nên dừng ngay sau đó
                    # và không tốn thêm gì.
                    if (cname in ocr_lib.NUMERIC_CLASSES and not t["coasted"]
                            and n_read < args.ocr_max_reads
                            and voter.best(tid)[0] is None):
                        val, sc = sign_ocr.read(frame, box, cname)
                        reads_per_track[tid] = n_read + 1
                        best_w_per_track[tid] = max(best_w_per_track.get(tid, 0.0), w)
                        if val is not None:
                            voter.add(tid, val, sc, w)
                    voted, weight = voter.best(tid)
                    meta = dict(t)
                    if voted is not None:
                        meta["value"] = voted
                        meta["value_weight"] = round(weight, 1)
                    signs.append((cname, t["confidence"], box, meta))
                # Nhớ lại cho các khung TÁI DÙNG kết quả biển báo. Không nhớ thì
                # 4/5 số khung mất track_id và mất luôn giá trị vừa đọc được.
                cached_signs = signs
            elif sign_ocr is not None:
                signs = cached_signs
            else:
                signs = [(c, p_, b, None) for c, p_, b in p.signs]

            objects = []
            for source, dets in (("detection", road), ("signs", signs)):
                for cls_name, conf, box, meta in dets:
                    z_model = sample_depth(p.depth, box) if p.depth is not None else 0.0
                    z_geom = geometric_depth(box, horizon, f_y, args.cam_height, args.max_depth_m)
                    if z_model > 0 and z_geom > 0:
                        depth_deltas.append(z_geom - z_model)
                    # Khi bỏ model depth, hình học TRỞ THÀNH nguồn chính — đúng
                    # vai trò LAYER1_MODEL_PLAN §1 giao cho nó.
                    z_primary = z_geom if args.depth_source == "geometry" else z_model
                    class_totals[cls_name] = class_totals.get(cls_name, 0) + 1
                    extra = {"source": source, "depth_model_m": z_model,
                             "depth_geom_m": z_geom, "depth_source": args.depth_source}
                    # track_id nằm trong extra_info chứ không phải trường riêng:
                    # contract Tầng 1 dùng RawObjectDetection (không có track_id),
                    # `AssociatedObject` mới là của Tầng 2. Để ở đây thì payload
                    # vẫn hợp lệ với contract mà Tầng 2 vẫn nhận được thứ nó cần.
                    if meta is not None:
                        extra.update(track_id=meta["track_id"], hits=meta["hits"],
                                     coasted=meta["coasted"])
                        # Giá trị đọc được nằm trong extra_info, đúng chỗ mà
                        # RawObjectDetection dành cho "speed_value, etc."
                        if "value" in meta:
                            extra["value"] = meta["value"]
                            extra["value_weight"] = meta["value_weight"]
                    objects.append({
                        "class_name": cls_name,
                        "confidence": round(conf, 4),
                        "bbox": box,
                        "depth_z": round(z_primary, 2),
                        "extra_info": extra,
                    })

            meas = scene_lib.measure(frame)
            weather, lighting = smoother.update(*scene_lib.classify(meas))
            payload = {
                "frame_metadata": {"frame_id": frame_id, "timestamp": round(frame_id / src_fps, 3)},
                "scene_understanding": {
                    "weather": args.weather or weather,
                    "lighting": args.lighting or lighting,
                },
                "objects": objects,
                "lanes": {"left_lane": lane_out["left_lane"], "right_lane": lane_out["right_lane"]},
            }

            if contract is not None:
                try:
                    contract.model_validate(payload)
                    validated += 1
                except Exception as exc:
                    if len(validation_errors) < 5:
                        validation_errors.append(f"frame {frame_id}: {exc}")

            jl.write(json.dumps(payload, ensure_ascii=False) + "\n")

            if writer is not None:
                road = [o for o in objects if o["extra_info"]["source"] == "detection"
                        and o["depth_z"] > 0]
                nearest = min(road, key=lambda o: o["depth_z"], default=None)
                extras = {
                    "n_obj": len(objects),
                    "n_sign": sum(1 for o in objects if o["extra_info"]["source"] == "signs"),
                    "lane_state": (
                        (f"GIU TAM {lane_out['hold_age']}f" if lane_out.get("held")
                         else f"{lane_out['n_bands_hit']} dai, {lane_out['width_m']}m")
                        if lane_out["left_lane"] else f"loai: {lane_out.get('reject', '-')}"),
                    "nearest": (f"{nearest['class_name']} {nearest['depth_z']:.1f}m"
                                if nearest else "-"),
                    "track_state": (f"{sum(1 for o in objects if o['extra_info'].get('coasted'))} coasting"
                                    if tracker is not None else "khong track"),
                    "horizon": f"y={horizon:.0f}px",
                    "gpu_ms": gpu_ms_per_frame[-1],
                    "fps": (processed + 1) / max(time.perf_counter() - t_pipeline, 1e-6),
                }
                writer.write(cv2.resize(render.compose(frame, p.mask, lane_out, payload, extras),
                                        (OUT_WIDTH, out_h)))
            processed += 1

    elapsed = time.perf_counter() - t_pipeline
    cap.release()
    if writer is not None:
        writer.release()

    per_model = layer1.report(processed)
    orin_total = sum(v.get("amortised_ms_per_frame", 0.0) for v in per_model.values()) * ORIN_FACTOR
    orin_total += LAYER23_CPU_MS

    report = {
        "source": str(args.source),
        "frames": processed,
        "start_frame": args.start_frame,
        "video_fps": round(src_fps, 2),
        "resolution": [src_w, src_h],
        "device": torch.cuda.get_device_name(0) if torch.cuda.is_available() else "cpu",
        "precision": "fp32" if args.fp32 else "fp16",
        "depth_source": args.depth_source,
        "schedule_hz": {k: round(src_fps / layer1.strides[k], 1) for k in layer1.strides},
        "strides": layer1.strides,
        "conf": {"detection": args.conf_det, "signs": args.conf_sign},
        "imgsz": layer1.imgsz,
        "latency_per_model": per_model,
        "pipeline": {
            "gpu_mean_ms_per_frame": round(float(np.mean(gpu_ms_per_frame)), 2),
            "gpu_p95_ms_per_frame": round(float(np.percentile(gpu_ms_per_frame, 95)), 2),
            "end_to_end_fps": round(processed / elapsed, 2),
            "note": "end_to_end gồm decode + vẽ + encode; trên Jetson không có các chi phí này",
        },
        "jetson_orin_nx_estimate": {
            "factor_from_3060": ORIN_FACTOR,
            "layer1_ms_per_frame": round(orin_total - LAYER23_CPU_MS, 2),
            "layer23_cpu_ms": LAYER23_CPU_MS,
            "total_ms_per_frame": round(orin_total, 2),
            "budget_30fps_ms": 33.3,
            "headroom_pct": round((33.3 - orin_total) / 33.3 * 100, 1),
            "warning": "hệ số 2.06x là ngoại suy từ spec, CHƯA đo trên Orin thật (trtexec)",
        },
        "tracking": {
            "enabled": tracker is not None,
            "conf_det": args.conf_det,
            "high_thresh": args.track_high,
            "low_thresh": args.track_low,
            "min_hits": args.track_min_hits,
            "max_age_frames": args.track_max_age,
            "tracks_emitted": n_tracked,
            "coasted_pct": round(n_coasted / max(n_tracked, 1) * 100, 1),
            "cpu_mean_ms": round(float(np.mean(track_ms)), 3) if track_ms else None,
            "cpu_p95_ms": round(float(np.percentile(track_ms, 95)), 3) if track_ms else None,
            "note": "coasted = khung đó không có detection khớp, hộp là dự đoán Kalman",
        } if tracker is not None else {"enabled": False},
        "sign_ocr": {
            "enabled": sign_ocr is not None,
            "model": "PP-OCRv3 (RapidOCR/onnxruntime) — det 2.3 + rec 10.2 + cls 0.6 MB",
            "calls": sign_ocr.calls if sign_ocr else 0,
            "cpu_mean_ms": round(sign_ocr.ms / sign_ocr.calls, 1)
                           if sign_ocr and sign_ocr.calls else None,
            "tracks_with_value": {str(k): voter.best(k)[0] for k in voter.votes
                                  if voter.best(k)[0] is not None},
            "note": "giá trị chốt bằng bỏ phiếu có trọng số (điểm OCR × bề rộng hộp) "
                    "trên toàn bộ vòng đời track biển báo",
        } if sign_ocr is not None else {"enabled": False},
        "detections": {
            "total": int(sum(class_totals.values())),
            "per_class": dict(sorted(class_totals.items(), key=lambda kv: -kv[1])),
        },
        "lanes": {
            "frames_with_both_lanes": frames_with_lanes,
            "coverage_pct": round(frames_with_lanes / max(processed, 1) * 100, 1),
            "measured_pct": round(lane_measured / max(processed, 1) * 100, 1),
            "held_pct": round(lane_held / max(processed, 1) * 100, 1),
            "band_source_counts": dict(sorted(lane_source_totals.items(), key=lambda kv: -kv[1])),
            "semantic_frames": sem_frames,
            "rejected_per_semantic_frame": dict(sorted(lane_rejects.items(), key=lambda kv: -kv[1])),
            "lane_width_m": {
                "median": round(float(np.median(lane_widths)), 2),
                "p05": round(float(np.percentile(lane_widths, 5)), 2),
                "p95": round(float(np.percentile(lane_widths, 95)), 2),
            } if lane_widths else None,
            "note": "marking = biên lấy từ class lane_marking; edge = lấy từ mép drivable_direct. "
                    "measured = đo được ở khung đó; held = giữ lại kết quả tốt gần nhất "
                    "(tối đa 12 khung ~0.4s) vì làn không thể biến mất trong 0.4 giây.",
        },
        "horizon": {
            "source": "cưỡng bức (--horizon-y)" if args.horizon_y is not None
                      else "điểm tụ hai biên làn, trung vị cửa sổ 60 frame",
            "median_y_px": round(float(np.median(horizons)), 1) if horizons else None,
            "p05_p95_y_px": [round(float(np.percentile(horizons, 5)), 1),
                             round(float(np.percentile(horizons, 95)), 1)] if horizons else None,
            "frame_height_px": src_h,
        },
        "depth_cross_check": {
            "samples": len(depth_deltas),
            "geom_minus_model_mean_m": round(float(np.mean(depth_deltas)), 2) if depth_deltas else None,
            "geom_minus_model_p95_m": round(float(np.percentile(depth_deltas, 95)), 2) if depth_deltas else None,
            "note": "intrinsics CHƯA hiệu chuẩn -> chênh lệch này chưa kết luận được model nào đúng",
        },
        "contract_validation": {
            "model": "Layer1_PerceptionOutput" if contract else None,
            "validated_frames": validated,
            "errors": validation_errors,
            "note": None if contract else "pydantic không có trong python3.14 -> bỏ qua kiểm tra",
        },
        "outputs": {
            "jsonl": str(jsonl_path),
            "video": None if args.no_video else str(args.outdir / f"{name}_layer1.mp4"),
        },
    }
    (args.outdir / f"{name}_layer1_report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False))
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
