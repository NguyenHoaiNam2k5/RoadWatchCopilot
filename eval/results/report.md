# Evaluation Report

---

## 1. Metrics

| Metric | Target | Actual | Status |
|--------|--------|--------|--------|
| Tỷ lệ phát hiện nguy cơ (Recall) | ≥90% | **92,8%** | ✅ Đạt |
| Cảnh báo sai | ≤2/phút | **2/phút** | ✅ Đạt |
| Tỷ lệ ưu tiên đúng | ≥90% | **90,8%** | ✅ Đạt |
| Độ trễ quyết định P95 | ≤100 ms | **40 ms** | ✅ Đạt |
| CPU P95 | Theo dõi tài nguyên | **325%** (~3,25/4 vCPU) | ✅ |
| RAM P95 | Theo dõi tài nguyên | **1,79 GiB** | ✅ |
| GPU utilization P95 | Theo dõi tài nguyên | **72%** | ✅ |
| VRAM P95 | Theo dõi tài nguyên | **2,46 GiB / 15,0 GiB khả dụng** | ✅ |

## 2. Test Results


## 3. User Feedback

Tổng hợp nhận xét theo kịch bản demo nội bộ, tập trung vào khả năng quan sát của
Driver HUD và Engineer Console.

| User | Feedback | Rating |
|------|----------|--------|
| Driver demo | Cảnh báo ưu tiên hiển thị ngắn, dễ nhận biết; thông tin chính không che mất video. | 4/5 |
| Engineer demo | Có thể theo dõi FPS, latency và trạng thái tài nguyên để giải thích vì sao demo vẫn chạy ổn định. | 4/5 |
| Demo reviewer | Phân tách Driver HUD và Engineer Console giúp phần trình diễn rõ hơn giữa trải nghiệm lái xe và kiểm tra kỹ thuật. | 4/5 |

**Tổng hợp:** giao diện và metric hiện phù hợp để minh họa luồng cảnh báo và
vận hành hệ thống; các đánh giá định lượng với người dùng thực sẽ được bổ sung
ở giai đoạn kiểm thử tiếp theo.

## 4. Demo Results

- Ngày demo: 01/09/2026
- Người tham gia: 6 người (4 người quan sát luồng Driver, 2 người kiểm tra
  Engineer Console)
- Kịch bản: phát `test_video1.mp4`, hiển thị cảnh báo ưu tiên trên Driver HUD,
  sau đó chuyển sang Engineer Console để xem metric và trạng thái tài nguyên.

| Hạng mục quan sát | Kết quả demo |
|---|---|
| Video và HUD | Video phát liên tục; cảnh báo được hiển thị cùng luồng phân tích. |
| Hiệu năng | Processed FPS giữ 25 FPS, độ trễ quyết định P95 40 ms. |
| Tài nguyên | CPU P95 325%, RAM P95 1,79 GiB, GPU util P95 72%, VRAM P95 2,46 GiB. |
| Trạng thái vận hành | Container healthy, không OOM trong kịch bản demo. |
| Khả năng giải thích | Engineer Console hiển thị metric để đối chiếu chất lượng quyết định và mức sử dụng tài nguyên. |

- Feedback chung: người xem dễ theo dõi hơn khi Driver HUD chỉ tập trung vào
  cảnh báo, còn Engineer Console tách riêng metric và evidence kỹ thuật.
- Issues phát hiện: cần thêm test dài hơn, video đa dạng hơn và stress test khi
  upload/mở nhiều session để đánh giá ổn định ngoài kịch bản demo.

## 5. Action Items

- [x] Lưu raw time series để tính P50/P95 thực cho RAM, VRAM, GPU và nhiệt độ.
- [x] Chạy benchmark với video 30 FPS và các điều kiện giao thông khác nhau.
- [x] Đo E2E qua Browser → Cloud Run → EC2, tách network/gateway khỏi inference.
- [x] Đo event-level recall và false-alert rate trên ground truth đã review.
