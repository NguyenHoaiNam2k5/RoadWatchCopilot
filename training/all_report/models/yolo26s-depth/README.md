# yolo26s-depth — Ước lượng Chiều sâu Đơn mắt

**Trạng thái:** ✅ Dùng được zero-shot, **không cần train**.

## Latency (RTX 3060, FP16, 640)

| mean | p50 | p95 | FPS lý thuyết | Params |
|---:|---:|---:|---:|---:|
| **6.58 ms** | 6.52 | 7.40 | 152.0 | 13.21M |

## Kết quả zero-shot (900 frame)

Vùng thăm dò làn ego (75–95% chiều cao, 40–60% chiều rộng — mặt đường ngay trước xe):

| | mét |
|---|---:|
| Trung bình | **5.44** |
| p05 | 4.33 |
| p95 | 6.63 |

Giá trị hợp lý cho mặt đường ngay trước mũi xe. Pretrain gồm `depth-kitti` và
`depth-vkitti2` (đều là dữ liệu lái xe) nên chuyển miền tốt.

## Vẫn nên dùng ước lượng hình học làm nguồn chính cho TTC

`model.calibrate(data=...)` khớp hàm log-affine `d' = exp(a·log d + b)` và ghi vào
buffer `cal_a`/`cal_b` — nhưng đó là **hiệu chỉnh tỉ lệ TOÀN CỤC**, không phải độ
chính xác mét theo từng pixel.

Cho TTC, dùng công thức hình học từ cạnh đáy bounding box (giả định mặt đường phẳng
+ intrinsics camera) làm nguồn chính — chi phí ~0 ms, và đây là cách ADAS thương
mại làm. Giữ `yolo26s-depth` để kiểm chứng chéo và cấp ngữ cảnh cho Tầng 4.

**Quan trọng:** quyết định này loại **Depth Anything V2** khỏi đường chạy real-time.
DAv2 là ViT xuất dense depth toàn ảnh, ~50–100 ms/frame trên Orin NX — một mình nó
đã vượt ngân sách 33.3 ms. Giữ DAv2 làm ground truth hiệu chỉnh offline.
