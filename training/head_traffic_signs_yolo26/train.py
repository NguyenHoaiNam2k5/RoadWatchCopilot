"""Train YOLO26s chuyên biệt nhận diện biển báo giao thông (27 class QCVN 41).

Đây là training Ultralytics TIÊU CHUẨN — không custom trainer, không hijack
get_model, không freeze backbone. Xem docs/ARCHITECTURE.md và báo cáo benchmark
tại training/report_yolo26/README.md để biết vì sao bỏ hướng HydraNet.

Chạy thử nhanh (kiểm tra pipeline, ~2 phút):
    python3.14 train.py --smoke

Chạy thật:
    python3.14 train.py --epochs 100

Bản P2 cho vật thể nhỏ (biển báo ở xa):
    python3.14 train.py --p2 --epochs 100

LƯU Ý MÔI TRƯỜNG: phải dùng /usr/bin/python3.14. venv edge_agent/.venv đang
active nhưng không có ultralytics; bộ đầy đủ nằm ở user site-packages và venv
chặn nó qua ENABLE_USER_SITE=False.
"""

from __future__ import annotations

import argparse
from pathlib import Path

MODULE_DIR = Path(__file__).resolve().parent
REPO_ROOT = MODULE_DIR.parents[1]
DEFAULT_DATA = REPO_ROOT / "data/RoadWatch_Dataset/traffic_signs_vn/dataset.yaml"
# Đã tải sẵn khi benchmark; nếu thiếu thì Ultralytics tự tải.
PRETRAINED = REPO_ROOT / "training/report_yolo26/weights/yolo26s.pt"


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--data", type=Path, default=DEFAULT_DATA)
    p.add_argument("--epochs", type=int, default=100)
    p.add_argument("--imgsz", type=int, default=1280,
                   help="Biển báo trung vị chỉ ~36px trên ảnh 2048px; dưới 1280 là mất chi tiết")
    p.add_argument("--batch", default="auto", help="Số nguyên, hoặc 'auto' (85%% VRAM)")
    p.add_argument("--device", default="0")
    p.add_argument("--workers", type=int, default=8)
    p.add_argument("--p2", action="store_true",
                   help="Dùng kiến trúc P2/4 cho vật thể nhỏ, nạp weights từ yolo26s.pt")
    p.add_argument("--name", default=None)
    p.add_argument("--patience", type=int, default=25)
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--resume", action="store_true")
    p.add_argument("--from-weights", type=Path, default=None,
                   help="Fine-tune tiếp từ checkpoint đã có, thay vì bắt đầu từ yolo26s.pt")
    p.add_argument("--mosaic", type=float, default=1.0,
                   help="0.0 = chạy pha TẮT MOSAIC mà lượt train đầu không kịp chạy tới")
    p.add_argument("--close-mosaic", type=int, default=15)
    p.add_argument("--lr0", type=float, default=0.01)
    p.add_argument("--lrf", type=float, default=0.01)
    p.add_argument("--cos-lr", action="store_true",
                   help="Lịch cosine — gọn hơn lịch tuyến tính khi trục epoch ngắn")
    p.add_argument("--optimizer", default="MuSGD",
                   help="ĐỪNG dùng 'auto': trainer.py:1113 tự chọn lr và BỎ QUA lr0")
    p.add_argument("--smoke", action="store_true",
                   help="Chạy thử 3 epoch trên 8%% dữ liệu ở imgsz 640 để kiểm tra pipeline")
    return p.parse_args()


def build_model(use_p2: bool, init=None):
    """Trả về model YOLO đã nạp weights pretrained."""
    from ultralytics import YOLO

    if init is not None:
        # Fine-tune tiếp: nạp thẳng checkpoint, KHÔNG dựng lại kiến trúc.
        return YOLO(str(init))
    weights = str(PRETRAINED) if PRETRAINED.is_file() else "yolo26s.pt"
    if not use_p2:
        return YOLO(weights)
    # yolo26s-p2 KHÔNG có checkpoint pretrained (utils/downloads.py không có
    # suffix -p2). Dựng kiến trúc P2 rồi nạp phần trùng tên từ yolo26s.pt:
    # backbone + neck được kế thừa, riêng head P2/4 khởi tạo mới.
    return YOLO("yolo26s-p2.yaml").load(weights)


def main() -> None:
    args = parse_args()
    data = args.data.expanduser().resolve()
    if not data.is_file():
        raise FileNotFoundError(
            f"Không thấy dataset YAML: {data}\n"
            "Chạy tools/dataset_processor/filter_tt100k_vn.py trước."
        )

    batch = args.batch if args.batch == "auto" else int(args.batch)
    cfg = {
        "data": str(data),
        "epochs": args.epochs,
        "imgsz": args.imgsz,
        "batch": 0.85 if batch == "auto" else batch,
        "device": args.device,
        "workers": args.workers,
        "project": str(MODULE_DIR / "runs"),
        "name": args.name or ("signs_p2" if args.p2 else "signs"),
        "seed": args.seed,
        "patience": args.patience,
        "resume": args.resume,
        "val": True,
        "plots": True,
        "save_period": 10,

        # ── Augmentation dành riêng cho biển báo ──────────────────────────
        # Lật ngang BẮT BUỘC = 0. Dataset có no_left_turn và no_right_turn là
        # hai class riêng, cùng direction_mandatory / lane_* mang mũi tên có
        # hướng. Mặc định Ultralytics fliplr=0.5 sẽ sinh ra nhãn SAI.
        "fliplr": 0.0,
        "flipud": 0.0,
        # Biển luôn dựng đứng; chỉ cho nghiêng nhẹ theo rung lắc camera.
        "degrees": 5.0,
        # Màu là ngữ nghĩa của biển (viền đỏ = cấm, nền xanh = hiệu lệnh),
        # nên hạn chế dịch hue; sáng/bão hoà thì nới hơn cho đủ đa dạng.
        "hsv_h": 0.010,
        "hsv_s": 0.50,
        "hsv_v": 0.40,
        "scale": 0.40,
        "translate": 0.10,
        "mosaic": args.mosaic,
        "close_mosaic": args.close_mosaic,
        # optimizer đặt TƯỜNG MINH. Lượt train đầu để "auto", và với
        # 8082 ảnh / batch 12 / 100 epoch = 67,350 iteration > 10,000 nên
        # trainer.py:1113 chọn MuSGD(lr=0.01) và BỎ QUA lr0 truyền vào.
        # Lần đó vô hại vì lr0 vốn đã là 0.01, nhưng fine-tune cần lr thấp
        # nên để "auto" là hỏng hẳn thiết kế.
        "optimizer": args.optimizer,
        "lr0": args.lr0,
        "lrf": args.lrf,
        "cos_lr": args.cos_lr,
        "mixup": 0.0,       # trộn hai biển thành ảnh chồng mờ là vô nghĩa
        "copy_paste": 0.0,
        "erasing": 0.0,     # che mất pictogram thì nhãn còn lại là sai
    }

    if args.smoke:
        cfg.update({
            "epochs": 3, "imgsz": 640, "batch": 8, "fraction": 0.08,
            "name": "smoke", "exist_ok": True, "patience": 0,
            "close_mosaic": 0, "plots": False, "save_period": -1,
        })
        print(">>> SMOKE TEST: 3 epoch / 8% dữ liệu / imgsz 640 — chỉ để kiểm tra pipeline\n")

    if args.from_weights is not None and not args.from_weights.is_file():
        raise FileNotFoundError(f"Không thấy weights khởi tạo: {args.from_weights}")
    model = build_model(args.p2, args.from_weights)
    print(f"Model: {args.from_weights if args.from_weights else ('yolo26s-p2 (weights từ yolo26s.pt)' if args.p2 else 'yolo26s')}")
    print(f"Data : {data}")
    print(f"imgsz={cfg['imgsz']}  batch={cfg['batch']}  epochs={cfg['epochs']}  fliplr=0.0")
    print(f"optimizer={cfg['optimizer']}  lr0={cfg['lr0']}  cos_lr={cfg['cos_lr']}  "
          f"mosaic={cfg['mosaic']}  close_mosaic={cfg['close_mosaic']}\n")

    results = model.train(**cfg)
    save_dir = Path(results.save_dir) if hasattr(results, "save_dir") else Path(cfg["project"]) / cfg["name"]
    print(f"\nXong. Weights: {save_dir/'weights'/'best.pt'}")
    print(f"Đánh giá chi tiết: python3.14 evaluate.py --weights {save_dir/'weights'/'best.pt'}")


if __name__ == "__main__":
    main()
