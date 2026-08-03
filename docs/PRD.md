# Product Requirements Document (PRD)
*Dự án: RoadWatch Copilot*

## 1. Tầm nhìn & Phạm vi (Vision & Scope)
- **Tầm nhìn:** Trở thành "người phụ lái" ảo thấu hiểu ngữ cảnh giao thông Việt Nam, cung cấp thông tin an toàn đúng lúc qua giọng nói, giúp tài xế phản xạ lập tức mà không rời mắt khỏi đường.
- **Ranh giới an toàn (Guardrails):** Hệ thống chỉ hỗ trợ **nhận thức và cảnh báo**. Tuyệt đối không can thiệp vào vật lý xe (không tự phanh/đánh lái).
- **Ràng buộc kỹ thuật:** Bắt buộc xử lý Offline 100% trên Jetson Orin Nano (Edge Computing) để đảm bảo độ trễ thấp nhất trong mọi điều kiện hạ tầng mạng.

## 2. Mục tiêu (Goals & MVP)
**Trong vòng 6 tuần:** Hoàn thành phiên bản MVP phân tích rủi ro từ video camera trước thời gian thực, với luồng xử lý hoàn chỉnh: 
`Video Input → AI Detection → Risk Evaluation → Alert Fusion → Tiếng Việt TTS → Web Dashboard Monitoring`.

## 3. Tính năng Cốt lõi (Core Features)
1. **Nhận diện & Theo dõi Đa mục tiêu:** Phát hiện phương tiện, người đi bộ và biển báo tốc độ bằng YOLO + ByteTrack. 
2. **Đánh giá Nguy cơ Va chạm (TTC):** Tính toán vận tốc tương đối và khoảng cách (Time-To-Collision) để phân loại 4 mức rủi ro (Info, Attention, Warning, Critical).
3. **Cảnh báo Lệch làn đường (LDW):** Theo dõi độ lệch tâm xe qua các frame liên tiếp để cảnh báo kịp thời.
4. **Alert Fusion & Debounce:** Động cơ quy tắc (Rule Engine) tự động lọc các cảnh báo trùng lặp, chọn ra mối nguy khẩn cấp nhất tại một thời điểm để phát cảnh báo.
5. **Giọng nói Tiếng Việt Offline:** Chuyển đổi cảnh báo thành câu lệnh giọng nói tự nhiên, chỉ rõ vị trí và hành động (VD: *"Cẩn thận người đi bộ phía trước"*).

## 4. User Stories Tiêu biểu
- **Là một tài xế**, tôi muốn cảnh báo bằng giọng nói tiếng Việt ngắn gọn, chỉ rõ vị trí mối nguy (trái/phải/trước) để tôi kịp thời xử lý mà không cần nhìn màn hình.
- **Là một tài xế**, tôi muốn hệ thống biết "im lặng" khi tình huống an toàn hoặc cảnh báo đã được phát trước đó, để tôi không bị mất tập trung (Alert fatigue).
- **Là một kỹ sư ADAS**, tôi muốn xem log phân tích của AI (Event Logs, FPS, mAP, Latency) theo thời gian thực trên Web Dashboard để tinh chỉnh thuật toán.

## 5. Lộ trình Nghiệm thu (Milestones)
- **Giai đoạn 1 (MVP):** Hoàn thiện Pipeline AI chạy mượt trên Jetson Orin Nano, tích hợp TTS offline và giao diện Web Dashboard giám sát Real-time.
- **Giai đoạn 2 (Scale):** Tối ưu hóa TensorRT, thêm khả năng đánh giá (Evaluation) trên các tệp dữ liệu thời tiết xấu, và hỗ trợ OTA Updates cho quản lý đội xe (Fleet Management).
