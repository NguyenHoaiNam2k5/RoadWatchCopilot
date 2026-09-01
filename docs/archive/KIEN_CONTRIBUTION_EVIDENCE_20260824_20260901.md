# Provenance đóng góp Đỗ Trung Kiên — 24/08–01/09/2026

Tài liệu này lưu bằng chứng cho phần việc của Đỗ Trung Kiên (`dtkien05`) trong
giai đoạn SLM ONNX và demo EC2/GCP. Nó bổ sung cho Worklog, không thay thế lịch
sử Git và không khẳng định một thay đổi đã ở `main` nếu commit gốc không là tổ
tiên trực tiếp của `main`.

## Commit có thể kiểm chứng

| Thời điểm (+07) | Commit | Nội dung | Trạng thái ở `main` |
|---|---|---|---|
| 28/08 22:29 | `1bb4b4d` | Async ONNX SLM explanations: prompt theo event, validator, worker/FIFO, fallback và persistence/UI contract | Bản nguồn phát triển; `main` hiện có implementation đã tiếp tục phát triển, không cherry-pick nguyên commit để tránh ghi đè runtime mới hơn |
| 28/08 22:52 | `5933716` | Tài liệu asset SLM đã xác minh | Nội dung được thay bằng hướng dẫn asset hiện hành |
| 28/08 22:58 | `755e46f` | Liên kết Drive asset SLM dùng chung | Hướng dẫn asset hiện hành là nguồn vận hành |
| 29/08 00:17 | `442562d` | Benchmark ONNX tái lập được | Script và báo cáo tóm tắt được đưa vào `eval/slm_onnx_benchmark/` |
| 30/08 14:14 | `2a0bf28` | Port CUDA SLM runtime lên base `web_demo` mới | Nội dung kỹ thuật đã được đối chiếu với runtime hiện tại; không copy commit để tránh hồi quy |
| 30/08 14:31 | `2143e1b` | Sửa evidence cho cut-in explanation | Được phản ánh trong schema/prompt runtime hiện hành, cần regression thay vì cherry-pick |
| 30/08 14:39 | `bd1aefd` | Speed classifier dùng ONNX CUDA | Được kiểm tra như yêu cầu CUDA model-head của deployment |
| 31/08 00:01 | `93c16e2` | Checkpoint EC2 gateway/deploy | Là mốc provenance cho luồng EC2/GCP sau đó được tài liệu hóa ở `docs/DEPLOY_PERSONAL_EC2_GCP.md` |

## Cách đánh giá evidence

- Các hoạt động nghiên cứu, thiết kế, kiểm thử vận hành và biên tập slide trong
  Worklog được đối chiếu từ hai log cục bộ không commit:
  `.ai-log/archive/2026-08-28.jsonl` và
  `.ai-log/archive/2026-09-01.jsonl`. Log giữ prompt/thời điểm; Worklog chỉ
  tóm tắt hoạt động và kết quả, không sao chép nội dung hội thoại.
- Benchmark ngày 28/08 là độc lập: không bao gồm video, perception, API,
  Cloud Run, queue contention hay cold start. Vì vậy Worklog chỉ dùng nó để
  chứng minh valid rate/latency sinh SLM, không dùng để claim hiệu năng E2E.
- JSON 99 lượt sinh không được đưa lại vào Git vì chứa artifact lớn và lặp lại;
  báo cáo tóm tắt, script tái lập và commit `442562d` cho phép audit phạm vi.
- Mã runtime đang vận hành phải được review theo source `main` hiện hành;
  historical branch là provenance, không phải rollback target.
- Hạ tầng EC2/Cloud Run và asset Drive là bằng chứng vận hành ngoài Git. Runbook
  hiện hành ghi cách tái lập, còn secret, PEM, IP riêng và model/video tuyệt đối
  không được commit.

## Ranh giới kỹ thuật được giữ nguyên

SLM chỉ tạo diễn giải kỹ sư sau sự kiện deterministic đã được chấp nhận. Nó
không tạo event, không thay đổi severity/ngưỡng, không quyết định TTC/distance,
không chặn HUD/TTS/cảnh báo và phải có fallback khi model/queue/validator lỗi.
