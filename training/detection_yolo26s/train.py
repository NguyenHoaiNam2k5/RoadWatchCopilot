"""Train YOLO26s phát hiện xe / người / đèn giao thông (7 class BDD100k).

Hai pha — đây là điểm khác biệt chính so với model biển báo:

  Pha 1: freeze=10 (backbone), lr0=0.01, ~5 epoch
         Head 7 class mới khởi tạo ngẫu nhiên tạo gradient rất lớn ở epoch đầu
         (xem model biển báo: cls=6.527 ở epoch 1). Mở backbone ngay sẽ phá
         feature COCO đã học tốt.

  Pha 2: không freeze, lr0=0.001, ~60 epoch
         Toàn mạng tinh chỉnh về domain lái xe.

KHÁC HOÀN TOÀN sai lầm HydraNet: ở đó backbone bị đóng băng VĨNH VIỄN và model
collapse. Ở đây đóng băng TẠM THỜI rồi mở.

    python3.14 train.py --smoke      # kiểm tra pipeline, ~5 phút
    python3.14 train.py              # chạy cả 2 pha
    python3.14 train.py --phase 2 --from-weights runs/phase1/weights/best.pt

LƯU Ý MÔI TRƯỜNG (máy local): phải dùng /usr/bin/python3.14. Venv
edge_agent/.venv đang active nhưng không có ultralytics.
"""

from __future__ import annotations

import argparse
from pathlib import Path

MODULE_DIR = Path(__file__).resolve().parent
REPO_ROOT = MODULE_DIR.parents[1]
DEFAULT_DATA = REPO_ROOT / "data/RoadWatch_Dataset/detection_bdd7/dataset.yaml"
PRETRAINED = REPO_ROOT / "training/report_yolo26/weights/yolo26s.pt"


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--data", type=Path, default=DEFAULT_DATA)
    p.add_argument("--imgsz", type=int, default=1280,
                   help="1280 = độ phân giải GỐC của BDD100k. 960 là thu nhỏ 0.75x và "
                        "bóp đèn giao thông (cạnh TB 21px) xuống 15.7px — xem TRAINING_REPORT.md §2.2")
    p.add_argument("--batch", default="auto")
    p.add_argument("--device", default="0")
    p.add_argument("--workers", type=int, default=8)
    p.add_argument("--phase", type=int, choices=[1, 2], default=None,
                   help="Chạy riêng một pha; mặc định chạy cả hai")
    p.add_argument("--from-weights", type=Path, default=None,
                   help="Weights khởi tạo cho pha 2 (mặc định lấy best.pt của pha 1)")
    p.add_argument("--epochs1", type=int, default=5)
    p.add_argument("--epochs2", type=int, default=30)
    p.add_argument("--patience", type=int, default=12)
    p.add_argument("--close-mosaic", type=int, default=8)
    # Pha tắt mosaic chạy RIÊNG. Đặt --mosaic 0.0 --close-mosaic 0 và khởi tạo từ
    # best.pt của lượt trước. Lý do tách hẳn ra: close_mosaic đếm ngược từ
    # `epochs` còn patience đếm từ ĐỈNH, nên không có cách nào bảo đảm pha đó
    # được chạy đủ dài trong cùng một lượt — v2 đặt 8 < 12 mà vẫn chỉ sống 2
    # epoch rồi bị early-stop cắt, và best.pt lại nằm TRƯỚC nó. Xem D.12.
    p.add_argument("--mosaic", type=float, default=1.0,
                   help="0.0 = pha tắt mosaic (fine-tune siết hộp)")
    p.add_argument("--lr0", type=float, default=None,
                   help="ghi đè lr0 của pha 2 (mặc định 0.001)")
    p.add_argument("--hsv-h", type=float, default=0.0,
                   help="0.0: màu CHÍNH LÀ nhãn của tl_*, và 19.7%% đèn vàng đang bị đoán thành đỏ")
    p.add_argument("--scale", type=float, default=0.4)
    p.add_argument("--name", default=None,
                   help="Tên run (mặc định phase1/phase2). Đặt tên mới để KHÔNG ghi đè "
                        "run cũ — `exist_ok=True` sẽ xoá chồng lên kết quả trước đó.")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--smoke", action="store_true",
                   help="2+2 epoch trên 5%% dữ liệu ở imgsz 640")
    return p.parse_args()


def common_cfg(args: argparse.Namespace, data: Path) -> dict:
    """Cấu hình dùng chung cho cả hai pha."""
    return {
        "data": str(data),
        "imgsz": args.imgsz,
        "batch": 0.85 if args.batch == "auto" else int(args.batch),
        "device": args.device,
        "workers": args.workers,
        "project": str(MODULE_DIR / "runs"),
        "seed": args.seed,
        "val": True,
        "plots": True,
        "save_period": 10,
        # Lịch cosine thay vì tuyến tính: lượt trước đặt epochs=60 rồi early-stop
        # ở 38, nên lr vẫn còn 0.00039 khi dừng — lịch LR bị kéo cho một chân
        # trời không bao giờ đi tới. Cosine trên đúng 30 epoch thì hội tụ gọn.
        "cos_lr": True,

        # ── Augmentation cho xe / người / đèn ─────────────────────────────
        # fliplr BẬT — ngược với model biển báo. Xe, người, đèn đối xứng qua
        # trục dọc nên lật ngang không đổi nhãn. (Model biển báo phải tắt vì
        # có no_left_turn / no_right_turn riêng biệt.)
        "fliplr": 0.5,
        "flipud": 0.0,
        "degrees": 0.0,      # camera hành trình gắn cố định, không nghiêng
        # Màu đèn CHÍNH LÀ nhãn (tl_red/yellow/green) nên hạn chế dịch hue.
        # hsv_h = 0.0, KHÔNG phải 0.010. Ma trận nhầm lẫn lượt trước: 19.7% đèn
        # vàng thật bị đoán thành tl_red. Bóng đèn chỉ vài pixel nên mọi dịch
        # hue đều ăn thẳng vào đặc trưng phân biệt duy nhất của ba class tl_*.
        "hsv_h": args.hsv_h,
        "hsv_s": 0.40,
        "hsv_v": 0.40,
        # scale 0.4 chứ không 0.5: 85% đèn giao thông đã nhỏ hơn 32px, thu nhỏ
        # thêm là chế tạo ra vật thể không thể phát hiện rồi phạt model vì nó.
        "scale": args.scale,
        "translate": 0.10,
        "mosaic": args.mosaic,
        "mixup": 0.0,
        # erasing có thể xoá mất bóng đèn nhỏ -> mất luôn thông tin màu.
        "erasing": 0.0,
        "copy_paste": 0.0,
    }


def run_phase1(args, data, cfg) -> Path:
    from ultralytics import YOLO

    weights = str(PRETRAINED) if PRETRAINED.is_file() else "yolo26s.pt"
    model = YOLO(weights)
    print(f"\n{'='*70}\nPHA 1 — đóng băng backbone (freeze=10), lr0=0.01, "
          f"{cfg['epochs']} epoch\n{'='*70}")
    print("Kiểm tra log có dòng \"Freezing layer 'model.0...'\" — nếu không thấy thì")
    print("freeze KHÔNG có hiệu lực (xem ultralytics/engine/trainer.py:352).\n")
    # optimizer PHẢI đặt tường minh. Với "auto", trainer.py:1113 chọn
    #   MuSGD(lr=0.01) nếu iterations > 10000, ngược lại AdamW(lr_fit)
    # và BỎ QUA lr0 ta truyền vào — làm hỏng toàn bộ thiết kế hai pha.
    res = model.train(optimizer="MuSGD", freeze=10, lr0=0.01, warmup_epochs=1.0,
                      close_mosaic=0, patience=0, name=args.name or "phase1",
                      exist_ok=True, **cfg)
    return Path(res.save_dir) / "weights" / "best.pt"


def run_phase2(args, data, cfg, init_weights: Path) -> Path:
    from ultralytics import YOLO

    if not init_weights.is_file():
        raise FileNotFoundError(f"Không thấy weights khởi tạo: {init_weights}")
    model = YOLO(str(init_weights))
    print(f"\n{'='*70}\nPHA 2 — mở toàn bộ, lr0=0.001, {cfg['epochs']} epoch\n"
          f"khởi tạo từ: {init_weights}\n{'='*70}\n")
    # Tường minh MuSGD lr0=0.001: nếu để "auto", pha 2 có 26,250 iteration nên
    # trainer.py:1113 sẽ chọn lr=0.01 — GẤP 10 LẦN ý định, trên backbone đã mở.
    # Đó đúng là kịch bản phá feature COCO mà hai pha sinh ra để tránh.
    # close_mosaic PHẢI nhỏ hơn patience, nếu không pha tắt mosaic là bất khả thi:
    # lượt trước epochs=60/close_mosaic=15 -> mosaic chỉ tắt từ epoch 45, mà
    # early-stop (patience=20) đã dừng ở epoch 38. Pha đó CHƯA TỪNG CHẠY —
    # đúng sai lầm đã ghi cho model biển báo. Xem TRAINING_REPORT.md §2.3.
    res = model.train(optimizer="MuSGD", lr0=args.lr0 or 0.001, warmup_epochs=3.0,
                      close_mosaic=args.close_mosaic, patience=args.patience,
                      name=args.name or "phase2", exist_ok=True, **cfg)
    return Path(res.save_dir) / "weights" / "best.pt"


def main() -> None:
    args = parse_args()
    data = args.data.expanduser().resolve()
    if not data.is_file():
        raise FileNotFoundError(
            f"Không thấy dataset YAML: {data}\n"
            "Chạy tools/dataset_processor/prepare_bdd100k_det.py trước."
        )

    cfg = common_cfg(args, data)
    if args.smoke:
        cfg.update({"imgsz": 640, "batch": 8, "fraction": 0.05,
                    "plots": False, "save_period": -1})
        args.epochs1, args.epochs2 = 2, 2
        print(">>> SMOKE TEST: 2+2 epoch / 5% dữ liệu / imgsz 640\n")

    phase1_cfg = {**cfg, "epochs": args.epochs1}
    phase2_cfg = {**cfg, "epochs": args.epochs2}

    best1 = args.from_weights
    if args.phase in (None, 1):
        best1 = run_phase1(args, data, phase1_cfg)
        print(f"\nPha 1 xong -> {best1}")

    if args.phase in (None, 2):
        if best1 is None:
            best1 = MODULE_DIR / "runs/phase1/weights/best.pt"
        best2 = run_phase2(args, data, phase2_cfg, Path(best1))
        print(f"\nPha 2 xong -> {best2}")
        print(f"Đánh giá: python3.14 evaluate.py --weights {best2}")


if __name__ == "__main__":
    main()
