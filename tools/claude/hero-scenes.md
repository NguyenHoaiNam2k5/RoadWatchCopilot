# Hero Scene Script

Canvas 2D. Loop 14s. Camera cố định nhìn từ sau-trên xe chủ (~35°).
Xe chủ ĐỨNG YÊN ở giữa dưới khung. Thế giới trôi ngược về phía người xem.
Phối cảnh giả: vạch làn hội tụ về điểm chân trời ở 38% chiều cao khung.

## Lớp vẽ (xa -> gần)
1. Nền + fog gradient về chân trời
2. Mặt đường + vạch làn dash (offset cuộn theo delta)
3. Xe / vật thể xung quanh
4. Trajectory — dải bo tròn, gradient trong suốt dần về xa
5. Xe chủ
6. Overlay HUD: bounding box, nhãn, số liệu

## Kịch bản

| Label | Giây | Diễn biến | Caption |
|---|---|---|---|
| `lane` | 0–3 | Đi thẳng giữa làn, trajectory thẳng màu accent | Lane Keeping Assist |
| `detect` | 3–6 | Xe cùng làn phía trước vào tầm. Box vẽ dần quanh nó, nhãn khoảng cách đếm 48m → 32m | Vehicle Detection & Ranging |
| `fcw` | 6–9 | Xe trước phanh gấp. Box chuyển đỏ, trajectory ngắn lại và đổi đỏ, chỉ báo TTC xuất hiện | Forward Collision Warning |
| `cutin` | 9–12 | Xe làn phải tạt vào. Box của nó hiện TRƯỚC khi chạm vạch làn. Trajectory uốn trái tránh | Cut-in Detection |
| `vru` | 12–14 | Người đi bộ + cone lề phải. Box vàng, trajectory lệch nhẹ trái | Vulnerable Road User |

Sau `vru`: crossfade 0.6s về `lane`.

## Ràng buộc kỹ thuật
- MỘT GSAP timeline duy nhất, mỗi cảnh có label đúng tên trên
- GSAP tween các số trong một object `state`; hàm `draw(ctx, state)` chỉ đọc và vẽ
- Không tween trực tiếp thuộc tính canvas
- Caption là DOM tuyệt đối đè trên canvas, KHÔNG vẽ text trong canvas