# Layer 4 Architecture Decisions

Các quyết định dưới đây được xem là accepted cho bốn phase. Muốn thay đổi phải cập nhật tài liệu và nêu rõ ảnh hưởng tới test/backward compatibility.

## ADR-001 — Không sửa contract L3 trong phạm vi hiện tại

L4 dùng `Layer3_DecisionOutput` hiện hữu. Mọi dữ liệu như `AlertEvent`, `GateResult` hoặc `WarningResult` là model nội bộ của L4.

Hệ quả:

- Chỉ có một `active_event` tại mỗi frame.
- Không biết track/object/relative position.
- Event episode phải được suy ra từ transition giữa các frame.
- Câu nói chỉ được tổng quát.

## ADR-002 — Frame vào, event ra

L3 vẫn hoạt động theo frame. Event Gate là state machine chuyển frame stream thành event stream.

Rule mặc định:

- `priority=3` hoặc `active_event=none`: không tạo voice event; đóng episode khi trở về `none`.
- P2 mới xuất hiện từ trạng thái idle: tạo đúng một `AlertEvent`.
- P2 tiếp tục: không tạo event lặp.
- P1 hoặc `mute_slm=true`: phát tín hiệu interrupt; không tạo voice event.
- P1 quay lại P2 cùng event: không phát lại cho đến khi đã thấy `active_event=none`.
- Frame ID cũ hoặc đảo thứ tự: bỏ qua và log.

Không periodic repeat trong phiên bản đầu.

## ADR-003 — Giao tiếp runtime bằng bộ nhớ

Trong cùng Edge Agent:

- Frame path: `asyncio.Queue` hoặc callback bất đồng bộ.
- Alert path: queue nhỏ, không để tích tụ stale warning.
- Interrupt path: `asyncio.Event`/callback trực tiếp, không xếp sau P2 FIFO.

File JSON là fixture/replay source, không phải message bus production. File watcher chỉ tồn tại để đáp ứng manual interrupt demo.

## ADR-004 — Không streaming

- SLM trả một câu hoàn chỉnh.
- Output Guard kiểm tra toàn câu.
- Piper sinh WAV hoàn chỉnh.
- Player phát WAV và có thể bị stop.

Token streaming có thể thêm sau, nhưng không được đưa vào bốn phase này.

## ADR-005 — Rule quyết định, SLM diễn đạt

SLM không được:

- Đổi priority.
- Tắt/mở mute.
- Thay TTC threshold.
- Tạo object, vị trí hoặc hành động không có trong input.
- Tự lái, phanh hoặc đánh lái.

Với một event đơn giản, template fallback phải luôn sẵn sàng. SLM là optional backend, không phải dependency để safety path hoạt động.

## ADR-006 — Output Guard fail closed

- Valid output: cho phép TTS.
- Invalid output: dùng deterministic fallback nếu event còn hiệu lực và không muted.
- Expired/muted output: drop hoàn toàn.
- Guard lỗi nội bộ: drop hoặc fallback an toàn; không phát raw model output.

## ADR-007 — Không benchmark trong kế hoạch này

Không đặt CI gate cho:

- TTFT dưới 1 giây.
- Trên 30 token/s.
- Interrupt vật lý dưới 100 ms.
- GPU utilization/FPS.

Test chỉ xác minh chức năng và state transition. Script có thể log thời gian để quan sát, nhưng không fail do khác biệt phần cứng.

## ADR-008 — Backend abstraction

Các protocol bắt buộc:

```python
class SLMBackend(Protocol):
    async def generate(self, prompt: str, cancel_event: asyncio.Event) -> str: ...

class TTSBackend(Protocol):
    async def synthesize(self, text: str, output_path: Path) -> Path: ...

class AudioPlayer(Protocol):
    async def play(self, path: Path) -> None: ...
    async def stop(self) -> None: ...
```

Test mặc định dùng fake implementations. Integration thật ưu tiên local `llama-server`; nếu rubric bắt buộc nhúng Python thì thêm `llama-cpp-python` adapter phía sau cùng protocol, không sửa orchestrator.

## ADR-009 — Model và voice là artifact ngoài Git

Không commit:

- `*.gguf`
- Piper `*.onnx` và voice config lớn
- WAV sinh ra
- cache model

Artifact được truyền bằng volume/path và checksum được ghi trong manifest/config deployment.

## ADR-010 — Audio Arbiter sở hữu playback

Chỉ Audio Arbiter được gọi `AudioPlayer`. SLM/TTS không tự mở thiết bị âm thanh.

Priority:

```text
urgent beep > L4 voice
```

Khi mute:

1. Set cancel event.
2. Stop player.
3. Xóa pending voice.
4. Không resume voice cũ khi unmute.

## Default configuration

Các default này nhằm giúp các chat triển khai nhất quán; tất cả phải override được bằng CLI/env khi phù hợp.

| Cấu hình | Default |
|---|---|
| `MAX_PROMPT_TOKENS` | 100, tính toàn bộ prompt đã render nếu tokenizer thật có sẵn |
| `MAX_WARNING_WORDS` | 12 |
| `ALERT_TTL_MS` | 1500 |
| `SLM_MAX_OUTPUT_TOKENS` | 32 |
| `SLM_TEMPERATURE` | 0.1 |
| `SLM_BACKEND` | `fake` trong test, `llama_server` trong smoke/demo thật |
| `SLM_BASE_URL` | `http://llama:8080` trong Docker |
| `TTS_BACKEND` | `fake` trong test, `piper` trong smoke/demo thật |
| P2 repeat | tắt |
| Invalid SLM output | template fallback |
| Muted/expired output | drop |

## Deterministic fallback phrases

Các câu ban đầu:

```text
FCW    → Chú ý nguy cơ va chạm phía trước.
LDW    → Chú ý xe đang lệch làn.
Cut-in → Chú ý phương tiện đang nhập làn.
```

Không có fallback cho `none`.

