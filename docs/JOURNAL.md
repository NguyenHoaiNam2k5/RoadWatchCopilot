# Weekly Journal — RoadWatch Copilot

Nhật ký này tổng hợp quá trình phát triển của owner Lê Kim Nam cùng AI Agent
từ `2026-08-02` đến `2026-09-01`. Các mốc được viết theo bằng chứng đã có;
những phần chưa có hardware hoặc ground truth được ghi là pending, không suy
diễn thành production validation.

## Tuần 1 — 02/08/2026–08/08/2026

### Mục tiêu

- Chốt problem statement, user, safety boundary và model inventory.
- Chọn kiến trúc local web, edge và AAOS simulation.
- Tạo roadmap có task ID, metric và fallback.

### Đã hoàn thành

- Xác định RoadWatch là trợ lý cảnh báo, không tự lái/phanh/đánh lái.
- Chốt object, traffic-sign, lane/drivable-area perception và TTS tiếng Việt.
- Phân biệt Driver HUD và Engineer Dashboard.

### Khó khăn và giải pháp

| Khó khăn | Giải pháp | Kết quả |
|---|---|---|
| Chưa có ô tô/camera/CAN thật | Dùng video replay và ghi rõ simulation boundary | Có MVP kiểm thử được |
| Laptop hạn chế tài nguyên | Dùng ONNX/DirectML local, Kaggle cho fine-tune | Không train nặng local |
| Nguy cơ quảng bá quá mức | Đặt guardrails và evidence gate | Claim được kiểm soát |

### Bài học

- Demo khả thi phải tách evaluation plane khỏi critical edge path.
- Model metric đơn lẻ không đủ; cần event và system metrics.

### Kế hoạch tuần sau

- Khóa data contract và replay pipeline.
- Bắt đầu test video, tracking và risk rules.

## Tuần 2 — 09/08/2026–15/08/2026

### Mục tiêu

- Hoàn thiện perception-to-alert MVP.
- Chuẩn hóa FCW, VRU, cut-in, cross-traffic, LDW và playback.
- Chuẩn bị data/fine-tune workflow.

### Đã hoàn thành

- Nối video → model → tracking → risk → AlertGovernor → TTS/HUD.
- Thêm event history, metrics và role-based Driver/Engineer flow.
- Xác định giới hạn TTC/distance proxy khi thiếu calibration.

### Khó khăn và giải pháp

| Khó khăn | Giải pháp | Kết quả |
|---|---|---|
| Box gần chưa chắc là nguy hiểm | Dùng temporal confirmation/path conflict | Giảm cảnh báo theo frame đơn |
| Tua/đổi video làm rò state | Reset session/tracker/audio/playback state | Replay tái lập tốt hơn |
| Fine-tune local không phù hợp | Tạo Kaggle preflight và quality gate | Training tách khỏi máy demo |

### Bài học

- Rule engine phụ thuộc chất lượng perception và tracking.
- Fallback phải được thiết kế trước khi promote model.

### Kế hoạch tuần sau

- Kiểm tra dataset và quality gate.
- Đánh giá object/lane/sign trên video thực tế.

## Tuần 3 — 16/08/2026–22/08/2026

### Mục tiêu

- Chạy pilot/full fine-tune có kiểm soát trên Kaggle.
- Đánh giá model candidate và traffic-sign behavior.
- Cải thiện tính nhất quán banner/TTS.

### Đã hoàn thành

- BDD100K/DAWN được dùng có kiểm soát; BARD được cách ly khi chưa đạt gate.
- Xây dựng promotion logic dựa trên event recall, false alerts và latency.
- Thêm temporal sign confirmation, speed arbitration và orientation policy.

### Khó khăn và giải pháp

| Khó khăn | Giải pháp | Kết quả |
|---|---|---|
| Kaggle input/version lỗi | Preflight mount/credential/GPU trước training | Job lỗi được dừng sớm |
| Nhiều biển cùng frame | Chọn theo lane relevance và temporal evidence | Giảm đọc sai tốc độ |
| Banner/TTS bất đồng | Dùng canonical event/message | Có thể kiểm tra equality |

### Bài học

- “Training complete” không đồng nghĩa “model promoted”.
- Biển báo cần cả orientation và lane binding, không chỉ classification.

### Kế hoạch tuần sau

- A/B TTS.
- Tích hợp SLM explanation sau critical path.

## Tuần 4 — 23/08/2026–29/08/2026

### Mục tiêu

- Ổn định TTS, UI, SLM và Traffic Context.
- Giảm alert overload trong giao thông đông.
- Kiểm tra cloud/AAOS/edge packaging.

### Đã hoàn thành

- Piper `vi_VN-vais1000-medium` được khóa làm release baseline, alias Trúc Ly.
- Audio single-owner, dedupe, speech lock và service-worker cache versioning.
- SLM explanation chạy bất đồng bộ, fallback khi thiếu model/queue/validator lỗi.
- Traffic Context v1 hỗ trợ `normal`/`dense`, selective audio và context beep.
- Driver HUD/Engineer Dashboard và playback controls được cải thiện.

### Khó khăn và giải pháp

| Khó khăn | Giải pháp | Kết quả |
|---|---|---|
| TTS bị lặp/cắt âm đầu | Canonical key, claim, serialize và cache fingerprint | Có audio audit lifecycle |
| Dense traffic tạo nhiều cảnh báo | Dense context + HUD-only cho event rủi ro thấp | Giữ critical preemption |
| SLM có thể làm chậm hệ thống | Explanation-only background worker | Critical không phụ thuộc SLM |

### Bài học

- Context policy giảm overload nhưng không sửa được miss/false perception.
- Cloud/AAOS hiện chứng minh tính khả thi tích hợp, chưa phải OEM validation.

### Kế hoạch tuần sau

- Hợp nhất landing/docs package.
- Hoàn tất tài liệu sản phẩm và release fallback.

## Tuần 5 — 30/08/2026–01/09/2026

### Mục tiêu

- Chuẩn hóa package RoadWatch Copilot và tài liệu chuyển giao.
- Đưa repository về cấu trúc dễ clone, dễ demo.
- Tạo bộ tài liệu phase2 theo handbook P-162 nhưng phản ánh đúng RoadWatch.

### Đã hoàn thành

- Landing page và RoadWatch app được hợp nhất trong package E2E.
- README, Drive asset bootstrap, Docker/Cloud/AAOS instructions được chuẩn hóa.
- Nhánh `ADAS_FOR_FRONTIER_CAMERA/main` hiển thị trực tiếp package RoadWatch ở root.

### Khó khăn và giải pháp

| Khó khăn | Giải pháp | Kết quả |
|---|---|---|
| Tài liệu generic khác runtime thực tế | Tách handbook, project spec và archive | Người đọc biết nguồn sự thật |
| Asset nặng không phù hợp Git | Drive/Kaggle/Cloud Storage + checksum | Repo nhẹ, setup vẫn tải được |
| Chưa có hardware xe thật | Ghi rõ simulator/evaluation boundary | Không overclaim production |

### Bài học

- Tài liệu tốt phải nói rõ tính năng, bằng chứng, giới hạn và fallback.
- Mỗi claim về realtime/safety cần gắn với hardware và dataset cụ thể.

### Kế hoạch tiếp theo

- Chạy review nội dung phase2/docs.
- Cập nhật evidence mới sau mỗi model/runtime release.
- Khi có hardware, bổ sung closed-course và Jetson benchmark thật.
