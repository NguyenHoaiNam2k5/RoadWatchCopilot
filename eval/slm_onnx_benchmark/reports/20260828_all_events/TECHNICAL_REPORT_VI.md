# RoadWatch SLM — benchmark ONNX CUDA 8 event

Ngày chạy: `2026-08-28T09:42:44Z`
Phạm vi: benchmark độc lập, không chạy RoadWatch/video/API/HTTP.
Model: `onnx-community/Qwen2.5-0.5B-Instruct`, artifact Q4F16 đã được kiểm tra
checksum trên EC2 benchmark. Runtime: ONNX Runtime CUDA ARM64, greedy decoding,
tối đa 128 token mới, ba lần lặp mỗi case.

| Event | Runs | Valid | Quality | P50 full | P95 full | P50 TTFT | Mean tok/s |
|---|---:|---:|---:|---:|---:|---:|---:|
| fcw | 36 | 100.0% | 100.0 | 1968.7 ms | 2093.5 ms | 102.0 ms | 49.1 |
| lead_vehicle_braking | 9 | 100.0% | 100.0 | 2732.0 ms | 2821.2 ms | 128.1 ms | 46.6 |
| vulnerable_road_user | 9 | 100.0% | 100.0 | 1169.8 ms | 1173.7 ms | 80.4 ms | 51.3 |
| cut_in | 9 | 100.0% | 100.0 | 1980.3 ms | 1993.3 ms | 104.8 ms | 48.9 |
| cross_traffic | 9 | 100.0% | 100.0 | 2029.3 ms | 2040.3 ms | 105.0 ms | 48.7 |
| ldw | 9 | 100.0% | 100.0 | 1094.9 ms | 1096.3 ms | 68.8 ms | 53.0 |
| speed_sign | 9 | 100.0% | 100.0 | 1678.3 ms | 1684.7 ms | 97.7 ms | 50.0 |
| traffic_sign | 9 | 100.0% | 100.0 | 991.4 ms | 994.7 ms | 69.8 ms | 52.4 |

Quality gate yêu cầu đúng event/identity/evidence/value-threshold, đúng một câu
tiếng Việt, không raw JSON key, không hallucinated physics/TTC và không action
advice. Mỗi event có prompt và one-shot riêng.

Kết luận: Qwen2.5-0.5B đạt 99/99 output hợp lệ trong baseline này. Đây là range
sanity để so sánh sau deploy, không phải SLA end-to-end. SLM phải chạy sau
accepted deterministic event, ngoài critical path warning/HUD/audio.

> Báo cáo tóm tắt này được giữ thay cho JSON thô 99 lượt sinh (bao gồm input và
> output), để repository không chứa artifact cồng kềnh. Xem provenance tại
> `docs/archive/KIEN_CONTRIBUTION_EVIDENCE_20260824_20260901.md`.
