# ❌ HydraNet Head 2 / Head 3 — ĐÃ BỎ

Giữ lại để tra cứu và tránh lặp lại sai lầm. **Không dùng cho phát triển tiếp.**

## Head 2 — Đèn giao thông: model collapse

Train 17 giờ trên Tesla T4 (15,000 ảnh BDD100k, imgsz 1280, batch 16). Chạy lên
`test_video3.mp4`:

| | Giá trị |
|---|---:|
| Frame xử lý | 5,402 |
| Frame có detection | **214** (4%) |
| Tổng detection | **238 — 100% class `red`** |
| yellow / green / none | **0 / 0 / 0** |

Tập train có `green` là class **NHIỀU NHẤT** (15,963 box) nhưng model xuất ra
**zero green**. Đây là collapse, không phải "cần train thêm".

Đối chứng: **YOLOv12s COCO nguyên bản, không train gì**, cho **395 traffic light
chỉ trong 70 giây đầu** cùng video đó.

Latency: **39.59 ms/frame** cho *một* head trên GPU desktop, chưa có neck, chưa có
4 head còn lại. Yêu cầu là 30 FPS (33.3 ms) cho **toàn bộ** Tầng 1.

## Nguyên nhân gốc: Ultralytics tự bỏ đóng băng

`ultralytics/engine/trainer.py:352-357`:

```python
elif not v.requires_grad and v.dtype.is_floating_point:
    LOGGER.warning(f"setting 'requires_grad=True' for frozen layer '{k}'. ...")
    v.requires_grad = True
```

`BaseTrainer` **bật lại gradient** cho mọi tham số `requires_grad=False` không nằm
trong `args.freeze` (chỉ nhận tên dạng `model.N.*`).

- **Head 3** đăng ký encoder là `self.backbone` → **backbone KHÔNG hề bị đóng băng**
  → mAP50 0.815. Nó "thành công" vì vô tình full fine-tune.
- **Head 2** đã sửa lỗi này (đặt `self.args.freeze`) → **thực sự bị đóng băng**
  → collapse.

**Head 3 tốt vì không bị freeze. Head 2 tệ vì bị freeze.** Đó là phản chứng trực
tiếp cho nguyên tắc số 1 của `TRAINING_STRATEGY_HYDRANET.md`.

## Ba lỗi kiến trúc khác

1. **Không có neck.** Code chỉ có backbone (layer 0–4) → `Detect`, trong khi
   `ARCHITECTURE.md` mô tả RepBiFPN/PAFPN.
2. **Chỉ một scale stride-8.** Không có P3/P4/P5 đa tỉ lệ.
3. **Bước "Gộp Trọng Số" bất khả thi.** Head 2 dùng layer 0–4 tên `model.0..4`;
   Head 3 dùng layer 0–9 tên `backbone.0..9` và backbone **đã train lệch** khỏi
   `yolo12s.pt`. Hai file `.pt` này không thể gộp. `merge_weights.py` chưa từng tồn tại.

## Head 3 — dữ liệu sai ngữ nghĩa

mAP50 0.815 / mAP50-95 0.600 (epoch 16, 38 class). Nhưng dataset có lỗi:
class tên `axle_load_limit` (282 box) thực chất là **"hết hạn chế tốc độ"**
(DP.134). Xem [`datasets/traffic_signs_vn/`](../../datasets/traffic_signs_vn/).

Nếu train theo tên đó, Tầng 3 sẽ nhầm "hết giới hạn tốc độ" thành "giới hạn tải
trọng" — quyết định sai hoàn toàn.

## Bài học

Động cơ của "decoupled heads" là **đúng** — nhãn khuyết giữa các bộ dữ liệu là vấn
đề thật. Nhưng cách hiện thực (shared backbone tự dựng + đóng băng + gộp weights)
là **sai**. Lời giải đúng: **các model riêng, tiêu chuẩn, full fine-tune**.
