"""Fine-tune yolo26s-sem: vùng chạy được + vạch kẻ đường (4 class BDD100k).

    0 = background
    1 = drivable_direct       làn đang đi
    2 = drivable_alternative  làn có thể chuyển sang
    3 = lane_marking          vạch kẻ đường

Vì sao không giữ nguyên class 'road' của Cityscapes: đo thực tế cho thấy
Cityscapes 'road' phủ 32.7% pixel còn BDD 'drivable' chỉ 21.0% — Cityscapes trả
lời "pixel này có phải mặt đường không", BDD trả lời "xe tôi có được đi vào đây
không". Tầng 2 (Cut-in Detection) cần định nghĩa thứ hai.

Hai pha như detection_yolo26s: head 19 class Cityscapes phải dựng lại thành 4
class, nên gradient ban đầu rất lớn. Đóng băng backbone vài epoch cho head ổn
định rồi mới mở.

    python3.14 train.py --smoke   # kiểm tra pipeline
    python3.14 train.py           # chạy thật (máy local)

LƯU Ý: phải dùng /usr/bin/python3.14 — venv edge_agent/.venv không có ultralytics.
"""

from __future__ import annotations

import argparse
from pathlib import Path

MODULE_DIR = Path(__file__).resolve().parent
REPO_ROOT = MODULE_DIR.parents[1]
DEFAULT_DATA = REPO_ROOT / "data/RoadWatch_Dataset/sem_bdd4/dataset.yaml"
PRETRAINED = REPO_ROOT / "training/report_yolo26/weights/yolo26s-sem.pt"


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--data", type=Path, default=DEFAULT_DATA)
    p.add_argument("--imgsz", type=int, default=640)
    p.add_argument("--batch", default="8")
    p.add_argument("--device", default="0")
    # 4 chứ không phải 8: máy local chỉ có 14 GB RAM, mỗi worker giữ ảnh
    # 1280x720 CỘNG mask cùng kích thước — nặng hơn dataloader detection nhiều.
    # Với workers=8 đã bị OOM killer giết ở iteration 13 (GPU mới dùng 1.3/12 GB,
    # nút thắt hoàn toàn là RAM hệ thống).
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--phase", type=int, choices=[1, 2], default=None)
    p.add_argument("--from-weights", type=Path, default=None)
    p.add_argument("--epochs1", type=int, default=3)
    p.add_argument("--epochs2", type=int, default=25)
    p.add_argument("--patience", type=int, default=10)
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--smoke", action="store_true")
    return p.parse_args()


def common_cfg(args: argparse.Namespace, data: Path) -> dict:
    return {
        "task": "semantic",
        "data": str(data),
        "imgsz": args.imgsz,
        "batch": 0.85 if args.batch == "auto" else int(args.batch),
        "device": args.device,
        "workers": args.workers,
        "project": str(MODULE_DIR / "runs"),
        "seed": args.seed,
        "val": True,
        "plots": True,

        # ── Augmentation cho segmentation mặt đường ───────────────────────
        # mosaic = 0: ghép 4 ảnh khác nhau phá vỡ hình học camera. Class
        # drivable_direct ("làn CỦA TÔI") chỉ có nghĩa trong phối cảnh của một
        # camera duy nhất — mosaic làm khái niệm đó vô nghĩa.
        "mosaic": 0.0,
        # Lật ngang an toàn: đổi bên trái/phải nhưng "làn đang đi" vẫn là làn
        # đang đi, "làn khác" vẫn là làn khác. Class không phụ thuộc bên.
        "fliplr": 0.5,
        "flipud": 0.0,
        # Nhẹ tay: phóng to/xoay mạnh làm sai lệch phối cảnh mặt đường.
        "degrees": 2.0,
        "scale": 0.25,
        "translate": 0.05,
        "hsv_h": 0.015,
        "hsv_s": 0.50,
        "hsv_v": 0.40,
        "mixup": 0.0,
        "copy_paste": 0.0,
        "erasing": 0.0,
    }


def run_phase1(cfg) -> Path:
    from ultralytics import YOLO

    weights = str(PRETRAINED) if PRETRAINED.is_file() else "yolo26s-sem.pt"
    model = YOLO(weights)
    print(f"\n{'='*70}\nPHA 1 — đóng băng backbone, lr0=0.01, {cfg['epochs']} epoch\n{'='*70}\n")
    # optimizer tường minh: với "auto", trainer.py:1113 bỏ qua lr0 ta truyền vào.
    res = model.train(optimizer="MuSGD", freeze=10, lr0=0.01, warmup_epochs=1.0,
                      patience=0, name="phase1", exist_ok=True, **cfg)
    return Path(res.save_dir) / "weights" / "best.pt"


def run_phase2(args, cfg, init_weights: Path) -> Path:
    from ultralytics import YOLO

    if not init_weights.is_file():
        raise FileNotFoundError(f"Không thấy weights khởi tạo: {init_weights}")
    model = YOLO(str(init_weights))
    print(f"\n{'='*70}\nPHA 2 — mở toàn bộ, lr0=0.001, {cfg['epochs']} epoch\n"
          f"khởi tạo từ: {init_weights}\n{'='*70}\n")
    res = model.train(optimizer="MuSGD", lr0=0.001, warmup_epochs=2.0,
                      patience=args.patience, name="phase2", exist_ok=True, **cfg)
    return Path(res.save_dir) / "weights" / "best.pt"


def main() -> None:
    args = parse_args()
    data = args.data.expanduser().resolve()
    if not data.is_file():
        raise FileNotFoundError(
            f"Không thấy dataset YAML: {data}\n"
            "Chạy tools/dataset_processor/prepare_bdd100k_sem.py trước."
        )

    cfg = common_cfg(args, data)
    if args.smoke:
        cfg.update({"imgsz": 640, "batch": 4, "fraction": 0.05, "plots": False})
        args.epochs1, args.epochs2 = 1, 1
        print(">>> SMOKE TEST: 1+1 epoch / 5% dữ liệu\n")

    best1 = args.from_weights
    if args.phase in (None, 1):
        best1 = run_phase1({**cfg, "epochs": args.epochs1})
        print(f"\nPha 1 xong -> {best1}")
    if args.phase in (None, 2):
        if best1 is None:
            best1 = MODULE_DIR / "runs/phase1/weights/best.pt"
        best2 = run_phase2(args, {**cfg, "epochs": args.epochs2}, Path(best1))
        print(f"\nPha 2 xong -> {best2}")


if __name__ == "__main__":
    main()
