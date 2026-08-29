# yolo26s-detect — Phát hiện Vật thể (COCO pretrained)

**Trạng thái:** Pretrain COCO, **cần fine-tune** trước khi dùng thật.

## Latency (RTX 3060, FP16, test_video3 frame 900–1800)

| imgsz | mean | p50 | p95 | FPS lý thuyết | File |
|---:|---:|---:|---:|---:|---|
| **640** | **6.11 ms** | 6.03 | 7.07 | 163.6 | [benchmark.json](benchmark.json) |
| 960 | 7.69 ms | — | 8.90 | 130.0 | [benchmark_imgsz960.json](benchmark_imgsz960.json) |
| 1280 | 12.07 ms | — | 14.24 | 82.9 | [benchmark_imgsz1280.json](benchmark_imgsz1280.json) |

**Thang độ phân giải KHÔNG bậc hai.** 640→960 chỉ tăng 1.26× (không phải 2.25×),
640→1280 tăng 1.98× (không phải 4×). Ở 640 model còn bị giới hạn bởi overhead
khởi chạy kernel chứ chưa bão hoà tính toán.

Hệ quả: lập luận "gộp model làm mọi frame phải chạy ở độ phân giải cao nên đắt" là
**sai**. Gộp và tách tốn ngang nhau (15.8 ms/frame). Lý do tách là nhãn khuyết.

## Nội dung phát hiện (900 frame)

| Class | yolo26s | [yolo12s](../yolo12s-detect/) |
|---|---:|---:|
| car | 3977 | 3947 |
| person | 557 | 518 |
| traffic light | 396 | 417 |
| bus | 220 | 224 |
| **motorcycle** | **207** | **371** |
| truck | 189 | 235 |

**YOLO26 nhanh hơn YOLOv12 ~16%** ở cùng số tham số (9.50M vs 9.26M) — phù hợp với
việc bỏ DFL (`reg_max: 1`) và NMS-free (`end2end: True`).

> ⚠️ **Chênh lệch `motorcycle` 207 vs 371 chưa được giải quyết.** Xe máy là phương
> tiện chủ đạo ở Việt Nam. Đây là **số đếm detection, không phải độ chính xác** —
> chưa có ground truth nên chưa biết yolo12s sinh false positive hay yolo26s bỏ
> sót. **Cần gán nhãn một đoạn ngắn để phân xử trước khi chốt model.**

## Việc cần làm

Fine-tune trên BDD100k với ~10 class: 6 phương tiện/người + **3 màu đèn**
(`tl_red`, `tl_yellow`, `tl_green`). Gộp đèn vào đây là **đúng** vì BDD100k gán
nhãn cả xe lẫn màu đèn trên **cùng ảnh** — không có vấn đề nhãn khuyết.

**Bỏ class `none`** (11,450 box, ~30% dữ liệu đèn) — nhìn giống hệt 3 màu kia, là
nghi phạm chính gây collapse ở [`legacy-hydranet`](../legacy-hydranet/).
