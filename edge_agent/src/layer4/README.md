# RoadWatch Copilot — Layer 4 Implementation Handbook

Tài liệu trong thư mục này là nguồn hướng dẫn chính để triển khai Tầng 4 qua bốn task/chat độc lập. Mỗi task chỉ thực hiện một phase, chạy đầy đủ test của phase đó và không tự mở rộng phạm vi sang phase tiếp theo.

## 1. Mục tiêu cuối cùng

Tầng 4 nhận `Layer3_DecisionOutput` theo từng frame, nhưng chỉ xử lý ngôn ngữ theo **event**:

```text
L3 frame stream
  → Event Gate
  → Prompt Generator
  → Local llama.cpp SLM (không streaming)
  → Output Guard + template fallback
  → Offline TTS
  → Audio Arbiter
```

Đường ngắt khẩn cấp không được chờ SLM:

```text
L3 mute_slm=true / priority=1
  → cancel hoặc discard SLM result
  → stop TTS playback
  → xóa pending voice
  → cho phép urgent beep chiếm loa
```

## 2. Phạm vi đã chốt

- Giữ nguyên contract L3 trong `edge_agent/src/contracts.py`.
- Input mock chính là `data/mock/L3_out_scenario_decision.json`.
- Mock là một danh sách 150 frame; runtime sẽ nhận từng frame riêng lẻ.
- L4 quan sát frame liên tục nhưng chỉ gọi PromptGen/SLM khi một P2 episode mới bắt đầu.
- Không token streaming và không streaming TTS.
- Câu SLM phải qua Output Guard trước khi chuyển sang TTS.
- Output không hợp lệ dùng template fallback; nếu muted hoặc expired thì drop, không fallback.
- Unit/integration test mặc định không cần model hoặc thiết bị âm thanh thật.
- Model thật, Piper thật và nghe loa là smoke/manual test opt-in.
- Không benchmark TTFT, token/s, FPS hay latency phần cứng trong bốn phase này.
- Không tuyên bố đạt chuẩn ADAS production hoặc tương đương Jetson từ kết quả Docker/AWS.

## 3. Giới hạn dữ liệu hiện tại

L3 hiện cung cấp:

- `frame_metadata.frame_id`
- `frame_metadata.timestamp`
- `decision_matrix.active_event`: `none`, `FCW`, `LDW`, `Cut-in`
- `decision_matrix.priority_level`: 1–3
- `decision_matrix.actuation_signals.audio`
- `decision_matrix.actuation_signals.visual`
- `decision_matrix.actuation_signals.mute_slm`
- `passthrough_context.scene_understanding.weather`
- `passthrough_context.scene_understanding.lighting`
- `passthrough_context.ttc_closest`

L4 **không biết** object class, track ID, vị trí trái/phải, khoảng cách metric hoặc TTC confidence. Vì vậy code không được tự thêm các dữ kiện đó vào prompt hoặc warning.

## 4. Bốn task triển khai

| Thứ tự | File | Kết quả chính |
|---|---|---|
| 1 | [01_FRAME_EVENT_PROMPT.md](./01_FRAME_EVENT_PROMPT.md) | Frame replay, internal models, Event Gate, PromptGen |
| 2 | [02_LOCAL_SLM_GUARD.md](./02_LOCAL_SLM_GUARD.md) | Fake/llama.cpp backend, Output Guard, fallback |
| 3 | [03_TTS_AUDIO_INTERRUPT.md](./03_TTS_AUDIO_INTERRUPT.md) | Piper adapter, player, Audio Arbiter, mute interrupt |
| 4 | [04_E2E_DOCKER_ACCEPTANCE.md](./04_E2E_DOCKER_ACCEPTANCE.md) | Orchestrator, CLI, Docker local, end-to-end acceptance |

Mỗi phase có một đoạn **Prompt cho chat mới** có thể copy trực tiếp.

## 5. Tài liệu bổ trợ bắt buộc đọc

- [ARCHITECTURE_DECISIONS.md](./ARCHITECTURE_DECISIONS.md): quyết định kỹ thuật và default configuration.
- [VALIDATION_MATRIX.md](./VALIDATION_MATRIX.md): danh sách test và nghiệm thu bằng cảm nhận.
- [FUTURE_CONTRACT_REFACTOR.md](./FUTURE_CONTRACT_REFACTOR.md): đề xuất contract tương lai, không triển khai trong bốn phase hiện tại.

## 6. Quy tắc dành cho agent ở chat mới

Trước khi code, agent phải:

1. Đọc toàn bộ Markdown trong `edge_agent/src/layer4/`.
2. Đọc `edge_agent/src/contracts.py` và mock L3 hiện tại.
3. Kiểm tra code/test mà phase trước đã tạo; không giả định phase trước hoàn hảo.
4. Chỉ triển khai phase được yêu cầu.
5. Không sửa contract L3 để làm test dễ hơn.
6. Không tải model/voice nếu người dùng chưa cung cấp hoặc cho phép.
7. Không commit model GGUF, Piper voice, WAV sinh ra hoặc artifact lớn.
8. Dùng fake backend cho test mặc định.
9. Chạy test cũ và test mới trước khi kết thúc.
10. Báo rõ test nào pass, test nào skip vì thiếu model/voice/audio device.

Nếu phát hiện thiết kế phase trước không tương thích, agent phải sửa tối thiểu và giải thích, không âm thầm viết một pipeline thứ hai.

## 7. Definition of Done cuối cùng

Layer 4 được coi là hoàn thiện về chức năng khi:

- 150 frame mock validate và replay được.
- Event Gate tạo đúng một P2 alert cho scenario hiện tại.
- Priority 1/mute không bao giờ tạo SLM voice.
- Prompt ngắn, không thêm dữ kiện và nằm trong giới hạn token theo tokenizer đã chọn.
- Fake SLM và local llama.cpp adapter dùng chung interface.
- SLM output luôn qua Output Guard.
- Invalid output dùng đúng fallback; muted/expired output bị drop.
- Fake TTS và Piper adapter dùng chung interface.
- Audio Arbiter dừng voice, xóa pending voice và không resume câu cũ sau mute.
- Full pipeline fake chạy deterministic trong pytest.
- Model/Piper smoke test chạy được khi có artifact local.
- Docker CPU local khởi động được với model được mount, không gọi cloud.
- Có script manual để nghe giọng và thử interrupt.

Các metric hiệu năng là công việc tiếp theo, không phải điều kiện pass của kế hoạch này.

## 8. Cây file đích dự kiến

Tên file có thể điều chỉnh nhỏ nếu repo phát triển, nhưng trách nhiệm module phải được giữ:

```text
edge_agent/
├── src/
│   ├── contracts.py
│   ├── main.py
│   └── layer4/
│       ├── __init__.py
│       ├── config.py
│       ├── models.py
│       ├── frame_replay.py
│       ├── event_gate.py
│       ├── prompt_generator.py
│       ├── slm_backend.py
│       ├── output_guard.py
│       ├── templates.py
│       ├── tts_backend.py
│       ├── audio_arbiter.py
│       ├── mute_watcher.py
│       └── orchestrator.py
├── tests/
│   └── layer4/
│       ├── conftest.py
│       ├── test_frame_replay.py
│       ├── test_event_gate.py
│       ├── test_prompt_generator.py
│       ├── test_slm_backend.py
│       ├── test_output_guard.py
│       ├── test_tts_backend.py
│       ├── test_audio_interrupt.py
│       └── test_pipeline.py
└── scripts/
    ├── run_l4_mock.py
    ├── run_slm_smoke.py
    ├── run_tts_smoke.py
    └── run_interrupt_demo.py
```

