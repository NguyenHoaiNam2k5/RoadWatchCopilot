# RoadWatch SLM ONNX benchmark

Benchmark này độc lập với RoadWatch: chỉ import leaf module
`web_demo/backend/roadwatch/slm.py` để dùng đúng prompt, tokenizer, manual
ONNX decoder và validator đang có trong source. Nó không start video, pipeline,
FastAPI, WebSocket hoặc HTTP service.

## Điều kiện

- Ba asset Qwen phải nằm tại `web_demo/models/qwen2.5-0.5b/`.
- Cần `onnxruntime-gpu`, `tokenizers`, `numpy` và CUDA runtime tương thích.
- Mặc định bắt buộc `CUDAExecutionProvider`; `--allow-non-cuda` chỉ dành cho
  smoke functional, không được dùng kết quả CPU làm bằng chứng benchmark GPU.

## Chạy lại

Từ repository root trên máy GPU:

```bash
python eval/slm_onnx_benchmark/benchmark_current_runtime.py --repeats 3 --max-new-tokens 128
```

Kết quả mới nằm trong `eval/slm_onnx_benchmark/reports/<UTC timestamp>/` gồm
JSON thô của lần chạy và bảng P50/P95/valid rate. Output chỉ đạt khi
`valid=true`, tức cùng validator runtime chấp nhận. Đây không phải benchmark
end-to-end của video/perception/API hoặc phép đo queue contention.

## Baseline lịch sử

[Báo cáo 2026-08-28](reports/20260828_all_events/TECHNICAL_REPORT_VI.md) ghi
baseline độc lập trên EC2 CUDA ARM64 với Qwen2.5-0.5B Q4F16, greedy decoding,
128 token tối đa, ba lần lặp mỗi case. Nó là range sanity để so sánh sau deploy,
không phải SLA. Provenance và giới hạn của số đo nằm trong
[`docs/archive/KIEN_CONTRIBUTION_EVIDENCE_20260824_20260901.md`](../../docs/archive/KIEN_CONTRIBUTION_EVIDENCE_20260824_20260901.md).
