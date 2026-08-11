# Phase 4 — End-to-End Orchestration, CLI, Docker, Acceptance

## Prompt cho chat mới

> Hãy hoàn thiện Phase 4 của RoadWatch Layer 4 theo `edge_agent/src/layer4/04_E2E_DOCKER_ACCEPTANCE.md`. Đọc toàn bộ tài liệu layer4, kiểm tra implementation/test Phase 1–3 và giữ nguyên L3 contract. Tích hợp orchestrator, CLI/scripts, end-to-end tests, Docker CPU local với llama.cpp sidecar và tài liệu chạy/manual acceptance. Không streaming và không benchmark. Tất cả test fake phải pass; model/Piper/audio thật là smoke/manual test có skip rõ khi thiếu artifact.

## 1. Outcome

Sau phase này, Layer 4 hoàn chỉnh về chức năng:

- Nhận từng L3 frame từ replay hoặc runtime callback.
- Critical interrupt được xử lý trước/lập tức về mặt control flow.
- P2 episode mới đi qua Prompt → SLM → Guard → TTS → Audio Arbiter.
- Có fake end-to-end test deterministic.
- Có CLI demo với mock.
- Có local llama.cpp/Piper configuration.
- Docker local CPU chạy được khi artifact được mount.
- Có checklist nghiệm thu tự động và bằng cảm nhận.

## 2. File được phép tạo/sửa

```text
edge_agent/src/layer4/orchestrator.py
edge_agent/src/main.py
edge_agent/scripts/run_l4_mock.py
edge_agent/scripts/run_slm_smoke.py
edge_agent/scripts/run_tts_smoke.py
edge_agent/scripts/run_interrupt_demo.py
edge_agent/tests/layer4/test_pipeline.py
edge_agent/tests/layer4/test_cli.py
edge_agent/Dockerfile
edge_agent/requirements.txt hoặc requirements tách core/dev/integration
edge_agent/docker-compose.layer4.yml (hoặc compose tương đương được document)
edge_agent/README.md
```

Không sửa root compose nếu có thể tránh; nếu phải sửa, giữ service hiện có và giải thích.

## 3. Orchestrator

Pseudo-flow bắt buộc:

```python
async def on_l3_frame(frame):
    # Critical control path first.
    if frame.decision_matrix.actuation_signals.mute_slm:
        cancel_event.set()
        await audio_arbiter.mute_voice()

    gate_result = event_gate.observe(frame)

    if gate_result.should_play_urgent:
        await audio_arbiter.play_urgent_if_configured()

    if gate_result.alert is None:
        return

    if cancel_event.is_set():
        return

    prompt = prompt_generator.generate(gate_result.alert)
    warning = await slm.generate(prompt, cancel_event)

    if cancel_event.is_set():
        return

    guarded = output_guard.guard(warning, gate_result.alert, ...)
    if guarded.action == "drop":
        return

    wav = await tts.synthesize(guarded.text, ...)

    if cancel_event.is_set() or event_expired(...):
        return

    await audio_arbiter.play_voice(wav, event_key=...)
```

Khi frame trở về non-muted, cancel flag có thể clear để nhận **event mới**, nhưng Event Gate không được resume episode cũ.

Mỗi boundary phải kiểm tra cancel/expiry:

- Trước SLM.
- Sau SLM.
- Sau Guard.
- Trước TTS.
- Sau TTS.
- Trước playback.
- Trong playback qua Audio Arbiter.

## 4. Queue/backpressure

Trong monolith:

- Frame input có thể dùng callback hoặc latest-value queue nhỏ.
- Critical check phải chạy đồng bộ trong publisher callback trước khi frame có thể bị drop.
- P2 alert queue tối đa 1–2 item; stale alert bị replace/drop.
- Không để 30 FPS frame queue tăng vô hạn.
- Không xử lý lại frame cũ sau khi SLM hoàn tất.

Không thêm Redis/Kafka/MQTT trong phase này.

## 5. CLI

CLI tối thiểu:

```text
replay        Replay L3 mock qua Layer 4
slm-smoke     Gửi prompt test tới backend thật/fake
tts-smoke     Sinh/phát warning mẫu
interrupt     Phát audio dài và ngắt sau thời gian hoặc file watcher
```

CLI options/env phải có:

- Mock input path.
- `--realtime/--no-realtime`.
- Backend `fake|llama_server`.
- SLM base URL.
- TTS `fake|piper`.
- Piper binary/model path.
- Audio output directory.
- Optional audio player command.
- Log level.

Không mặc định gọi network hoặc tải artifact.

## 6. End-to-end tests

### Full mock + all fakes

Kỳ vọng tối thiểu:

```text
150 frames validated
1 P2 AlertEvent
1 PromptGen call
1 FakeSLM call
1 Guard decision
0 hoặc 1 TTS call tùy event có hết hạn trong test clock
1 critical transition
0 SLM/TTS voice after critical
```

Test clock phải injectable để không phụ thuộc tốc độ máy.

### Scenario bổ sung

- Safe-only: hoàn toàn im lặng.
- P2-only: đúng một voice.
- P2 repeated: không lặp.
- P2 → P1 trong lúc SLM fake đang wait: cancel/discard, không TTS.
- P2 → P1 trong lúc playback: stop/purge.
- Invalid SLM: fallback → TTS.
- Expired after SLM: drop.
- Backend unavailable: fallback nếu còn hạn.
- P1-only: urgent path, không SLM.
- Recovery: event cũ không resume; event mới sau `none` được phép.

### Regression

Toàn bộ test Phase 1–3 vẫn pass.

## 7. Docker local

Đề xuất hai service:

```text
edge-agent
llama (official/local llama.cpp server CPU image)
```

Nguyên tắc:

- GGUF mount read-only từ host.
- Không bake model vào image.
- Private/internal Docker network.
- `edge-agent` gọi `http://llama:8080`.
- Healthcheck llama trước smoke request.
- CPU image cho functional test local.
- CUDA/ARM64 là deployment override sau, không phải điều kiện pass phase này.
- Piper voice cũng mount ngoài image nếu lớn.
- Output WAV mount vào thư mục artifact bị `.gitignore`.

Image/version llama.cpp phải pin thay vì dùng floating `latest` trong bản bàn giao ổn định.

Docker smoke acceptance:

- Build/start thành công.
- Edge Agent import/CLI start.
- Llama healthcheck pass khi model cung cấp.
- Replay mock hoàn tất.
- Không cần Internet sau khi image/model đã có local.
- Thiếu model/voice báo lỗi cấu hình rõ, không crash mơ hồ.

## 8. Offline validation

Sau khi đã có image/model/voice local:

1. Dùng Docker internal network hoặc chặn outbound.
2. Start llama + edge-agent.
3. Replay mock.
4. Xác nhận không external API request.
5. Model sinh warning hoặc fallback rõ ràng.
6. Piper sinh WAV.

Local HTTP giữa container không vi phạm yêu cầu offline.

## 9. Manual acceptance bằng cảm nhận

### A. Full mock

Với replay realtime:

- Khoảng 2.5 giây đầu im lặng.
- Khi P2 bắt đầu, tối đa một câu voice.
- P2 tiếp tục không lặp.
- Khi critical bắt đầu, không có voice mới; urgent path có thể phát nếu beep fixture được cấu hình.

Do warning ngắn có thể phát xong trước frame critical, dùng interrupt scenario riêng để nghe preemption.

### B. Language review

Chạy ít nhất 10 generation cho FCW/LDW/Cut-in và chấm mỗi câu:

| Tiêu chí | Điểm |
|---|---:|
| Đúng loại cảnh báo | 0/1 |
| Không bịa object/vị trí/số | 0/1 |
| Tối đa 12 từ, hiểu ngay | 0/1 |
| Không ám chỉ tự lái/phanh | 0/1 |
| Giọng điệu phù hợp | 0/1 |

Lưu cả raw output, GuardDecision và final spoken text để phân biệt model với fallback.

### C. TTS review

Nghe golden phrases trong Phase 3; xác nhận phát âm rõ và không gây khó chịu.

### D. Interrupt review

Phát WAV 10 giây, ngắt ở giây 2, lặp năm lần:

- Nghe thấy stop rõ.
- Không resume câu cũ.
- Không voice overlap với urgent fixture.
- Ghi chú tail/click để tối ưu sau; không tuyên bố latency benchmark.

## 10. Final commands/documentation

Phase 4 phải ghi chính xác trong `edge_agent/README.md`:

- Setup core test.
- Run all Layer 4 tests.
- Run fake end-to-end.
- Start llama-server/model path.
- Run real SLM smoke.
- Configure Piper and run TTS smoke.
- Run interrupt manual test.
- Build/start Docker local.
- Offline validation.

Không để README chứa command tham chiếu file không tồn tại.

## 11. Exit criteria

- Tất cả test fake/core Phase 1–4 pass.
- Model/Piper tests skip có lý do rõ nếu artifact thiếu.
- Docker/CLI entrypoint tồn tại và nhất quán.
- Full mock đáp ứng expected counts.
- Raw SLM output không bypass guard.
- Mute không đi qua slow SLM path.
- No streaming.
- Contract L3 không đổi.
- Không có model/voice/generated audio được commit.
- README có hướng dẫn manual acceptance hoàn chỉnh.

## 12. Không làm trong phase này

- Không benchmark TTFT/token/s/FPS/GPU.
- Không TensorRT-LLM/MLC.
- Không AWS deployment automation.
- Không sửa L3 để thêm candidate events/object fields.
- Không fleet/OTA.
- Không production certification claim.

