# Phase 1 — Frame Replay, Event Gate, Prompt Generator

## Prompt cho chat mới

> Hãy triển khai Phase 1 của RoadWatch Layer 4 theo `edge_agent/src/layer4/01_FRAME_EVENT_PROMPT.md`. Trước khi sửa code, đọc toàn bộ Markdown trong `edge_agent/src/layer4/`, `edge_agent/src/contracts.py` và mock `data/mock/L3_out_scenario_decision.json`. Chỉ làm Phase 1: internal models/config, frame replay, Event Gate và Prompt Generator cùng test. Không sửa contract L3, không tích hợp SLM/TTS và không tải model. Chạy toàn bộ test liên quan, báo kết quả và các giả định.

## 1. Outcome

Sau phase này, hệ thống có thể:

1. Đọc và validate mock L3.
2. Replay từng frame ở chế độ nhanh hoặc realtime.
3. Chuyển frame stream thành event stream không lặp.
4. Tạo prompt ngắn từ đúng dữ kiện hiện có.
5. Chứng minh scenario 150 frame chỉ tạo một P2 alert và một critical transition.

Không có inference model hoặc audio trong phase này.

## 2. File được phép tạo/sửa

Tối thiểu:

```text
edge_agent/src/layer4/__init__.py
edge_agent/src/layer4/config.py
edge_agent/src/layer4/models.py
edge_agent/src/layer4/frame_replay.py
edge_agent/src/layer4/event_gate.py
edge_agent/src/layer4/prompt_generator.py
edge_agent/tests/layer4/conftest.py
edge_agent/tests/layer4/test_frame_replay.py
edge_agent/tests/layer4/test_event_gate.py
edge_agent/tests/layer4/test_prompt_generator.py
```

Có thể sửa `edge_agent/requirements.txt` hoặc thêm dev requirements nếu chỉ để chạy pytest/Pydantic, nhưng không thêm llama/Piper.

Không sửa `edge_agent/src/contracts.py`, trừ khi chỉ sửa encoding/comment không ảnh hưởng schema và thật sự cần thiết; mặc định không sửa.

## 3. Internal models

Thiết kế dataclass hoặc Pydantic model nhẹ:

```python
class AlertEvent:
    source_frame_id: int
    source_timestamp: float
    event_type: Literal["FCW", "LDW", "Cut-in"]
    priority_level: Literal[2]
    ttc_closest: float
    weather: str
    lighting: str
    created_monotonic: float
    expires_monotonic: float

class GateResult:
    alert: AlertEvent | None
    should_mute: bool
    should_play_urgent: bool
    episode_closed: bool
    ignored_reason: str | None
```

`AlertEvent` là nội bộ L4, không ghi ngược về contract L3.

Config tối thiểu:

```python
alert_ttl_ms = 1500
max_prompt_tokens = 100
max_warning_words = 12
```

Config không chứa hard-coded đường dẫn máy cá nhân.

## 4. Frame replay

API gợi ý:

```python
def load_l3_frames(path: Path) -> list[Layer3_DecisionOutput]: ...

async def replay_l3_frames(
    frames: Sequence[Layer3_DecisionOutput],
    on_frame: Callable[[Layer3_DecisionOutput], Awaitable[None]],
    *,
    realtime: bool,
    fps: float = 30.0,
) -> None: ...
```

Yêu cầu:

- Đọc file một lần, không poll file theo frame.
- Validate mọi item bằng `Layer3_DecisionOutput`.
- Reject root không phải JSON list.
- `realtime=False` không sleep, dùng cho test.
- `realtime=True` ưu tiên delta timestamp hợp lệ; fallback `1/fps`.
- Không sửa input file.
- Không phụ thuộc current working directory; path do caller truyền.

Lưu ý scenario thực tế hiện có 76 frame safe, 45 frame P2 và 29 frame P1. Test theo dữ liệu thực tế, không theo comment off-by-one của generator.

## 5. Event Gate state machine

State tối thiểu:

```text
IDLE
P2_ACTIVE(event_type)
P1_MUTED(event_type)
```

Rule bắt buộc:

| Input | Kết quả |
|---|---|
| `active_event=none`, priority 3 | Không alert; đóng episode nếu có |
| P2 khi đang IDLE | Tạo đúng một AlertEvent |
| Cùng event P2 tiếp tục | Không tạo alert |
| P2 đổi sang event type khác mà không qua `none` | Đóng event cũ và tạo event mới; log transition |
| P1 hoặc `mute_slm=true` | `should_mute=true`, không AlertEvent |
| P1 có `audio=urgent_beep` | `should_play_urgent=true` |
| P1 → cùng event P2 | Không tạo lại cho đến khi qua `none` |
| Frame ID <= frame đã xử lý | Bỏ qua |

Không thêm cooldown thời gian hoặc periodic repeat ở Phase 1.

`should_mute` phải phản ánh frame hiện tại. Event Gate không trực tiếp phát audio.

## 6. Prompt Generator

API gợi ý:

```python
class TokenCounter(Protocol):
    def count(self, text: str) -> int: ...

def generate_prompt(
    event: AlertEvent,
    token_counter: TokenCounter,
    max_tokens: int = 100,
) -> str: ...
```

Context pruning:

- Bỏ `weather=clear`.
- Bỏ `lighting=day`.
- Giữ `rainy`, `foggy`, `night`, `twilight` nếu có.
- TTC chỉ là tín hiệu context, format tối đa một chữ số thập phân.
- Không thêm object, track, trái/phải, khoảng cách mét hoặc hành động tự động.
- Prompt yêu cầu đúng một câu tiếng Việt, tối đa 12 từ, không thêm dữ kiện.

Ví dụ hợp lệ:

```text
Sự kiện FCW; TTC 2.0 giây; trời mưa; ban đêm. Viết đúng một cảnh báo tiếng Việt, tối đa 12 từ; không thêm dữ kiện.
```

Prompt có thể ngắn hơn, nhưng phải deterministic.

Token count Phase 1 dùng fake/simple injected counter. Phase 2 sẽ kiểm tra lại bằng tokenizer/model thật. Nếu vượt giới hạn:

1. Prune context phụ.
2. Dùng prompt tối giản theo event.
3. Nếu vẫn vượt, raise lỗi có kiểu rõ ràng; không cắt chuỗi tùy tiện.

## 7. Tests bắt buộc

### Frame replay

- Load đủ 150 frame mock.
- Mỗi item đúng Pydantic contract.
- Giữ đúng frame order.
- Reject invalid root.
- Reject invalid item và báo index.
- Fast replay gọi callback 150 lần.
- Realtime test dùng clock/sleep fake, không chờ thật 5 giây trong unit test.

### Event Gate

- Mock đầy đủ cho đúng `1 alert`, `1 critical transition`.
- 76 safe frame không alert.
- 45 P2 frame chỉ một alert.
- 29 P1 frame không alert.
- Repeated P2 không lặp.
- P2 → P1 set mute.
- P1 → P2 không resume.
- `none` reset episode.
- Event type đổi tạo event mới theo rule.
- Duplicate/out-of-order frame bị ignore.

### Prompt Generator

- FCW rainy/night giữ context cần thiết.
- Clear/day bị prune.
- LDW/Cut-in không bịa direction/object.
- Prompt deterministic.
- TTC format ổn định.
- Unicode tiếng Việt đúng.
- Token budget được kiểm tra.
- Counter báo vượt budget kích hoạt minimal fallback hoặc typed error.

## 8. Lệnh test dự kiến

Agent phải điều chỉnh theo package/import thực tế nhưng cuối phase phải cung cấp một lệnh ổn định, ví dụ:

```powershell
python -m pytest edge_agent/tests/layer4/test_frame_replay.py `
  edge_agent/tests/layer4/test_event_gate.py `
  edge_agent/tests/layer4/test_prompt_generator.py -v
```

Không dùng model, network hoặc audio device.

## 9. Exit criteria

- Tất cả test Phase 1 pass.
- Contract L3 không đổi.
- Không có dependency SLM/TTS.
- Full mock tạo đúng một P2 event.
- API/module có docstring và type hints đủ để Phase 2 dùng lại.
- Agent cập nhật README chỉ nếu tên module/lệnh test thật khác kế hoạch.

## 10. Không làm trong phase này

- Không cài llama.cpp.
- Không tải GGUF.
- Không tạo warning text bằng model.
- Không Piper/pyttsx3.
- Không playback hoặc interrupt audio.
- Không Docker/AWS.
- Không benchmark.

