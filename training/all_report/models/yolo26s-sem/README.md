# yolo26s-sem — Phân vùng Ngữ nghĩa (Cityscapes pretrained)

**Trạng thái:** Vùng chạy được dùng ngay; **vạch kẻ đường cần fine-tune**.

## Latency (RTX 3060, FP16, 640)

| mean | p50 | p95 | FPS lý thuyết | Params |
|---:|---:|---:|---:|---:|
| **5.57 ms** | 5.46 | 6.52 | 179.6 | 6.49M |

Nhẹ hơn YOLOPv2 (38.9M tham số, E-ELAN) rất nhiều — đây là lý do ngân sách Jetson
được cải thiện so với ước tính ban đầu.

## Kết quả zero-shot (900 frame)

Tỉ lệ pixel trung bình mỗi frame:

| Class | % |
|---|---:|
| `road` | **39.12** |
| `sky` | 25.64 |
| `vegetation` | 24.67 |
| `car` | 3.10 |
| `building` | 2.68 |
| `sidewalk` | 1.05 |

✅ **Vùng chạy được (drivable area) dùng được ngay, không cần fine-tune** — class
`road` cho tỉ lệ hợp lý với góc camera hành trình.

❌ **Không có class vạch kẻ đường.** Cityscapes 19 class không tách lane marking;
vạch bị nuốt vào `road`. Muốn có lane geometry thì **bắt buộc fine-tune** trên
BDD100k lane masks hoặc CULane.
