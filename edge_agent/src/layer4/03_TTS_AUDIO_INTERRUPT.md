# Phase 3 — Offline TTS, Audio Arbiter, Hardware-Style Interrupt

## Prompt cho chat mới

> Hãy triển khai Phase 3 của RoadWatch Layer 4 theo `edge_agent/src/layer4/03_TTS_AUDIO_INTERRUPT.md`. Đọc toàn bộ Markdown trong layer4 và chạy test Phase 1–2 trước. Chỉ làm TTS backend không streaming, fake/Piper adapters, AudioPlayer, Audio Arbiter, mute watcher/manual interrupt script và test. Không tích hợp full orchestrator/Docker. Không sửa L3 contract. Test mặc định không cần voice model hoặc loa; Piper/loa là opt-in manual smoke.

## 1. Prerequisite

- Event/Prompt/SLM/Guard của Phase 1–2 đã pass.
- Warning chuyển sang audio luôn là câu hoàn chỉnh đã được guard.
- Không cho TTS nhận raw model output.

## 2. Outcome

Sau phase này:

- Có `TTSBackend` và fake backend.
- Có Piper adapter offline sinh WAV hoàn chỉnh.
- Có `AudioPlayer` abstraction và fake player.
- Có Audio Arbiter sở hữu playback.
- `mute_slm=true` có thể stop voice, purge queue và không resume câu cũ.
- Có manual script phát câu dài rồi ngắt để người dùng nghe bằng tai.
- Có optional file watcher cho bài test hai terminal, nhưng runtime chính vẫn dùng in-memory event.

## 3. File được phép tạo/sửa

```text
edge_agent/src/layer4/tts_backend.py
edge_agent/src/layer4/audio_arbiter.py
edge_agent/src/layer4/mute_watcher.py
edge_agent/src/layer4/config.py
edge_agent/src/layer4/models.py
edge_agent/tests/layer4/test_tts_backend.py
edge_agent/tests/layer4/test_audio_interrupt.py
edge_agent/tests/layer4/test_mute_watcher.py
edge_agent/scripts/run_tts_smoke.py
edge_agent/scripts/run_interrupt_demo.py
```

Không bắt buộc tích hợp vào `main.py` cho tới Phase 4.

## 4. TTS interface

```python
class TTSBackend(Protocol):
    async def synthesize(self, text: str, output_path: Path) -> Path: ...
```

Yêu cầu chung:

- Input không rỗng.
- Output path do caller hoặc temp/cache manager cung cấp.
- Trả về WAV đã tồn tại, không rỗng và có format đọc được.
- Không trực tiếp phát audio.
- Không gọi cloud.
- Typed errors cho unavailable/synthesis failure/invalid output.

### FakeTTSBackend

- Ghi lại text nhận được.
- Tạo fixture WAV nhỏ hợp lệ hoặc trả fixture có sẵn.
- Hỗ trợ forced error.
- Không phụ thuộc OS audio.

### PiperTTSBackend

Config qua path/env:

```text
PIPER_BIN_PATH
PIPER_MODEL_PATH
PIPER_MODEL_CONFIG_PATH (nếu voice yêu cầu)
```

Yêu cầu:

- Không hard-code path máy cá nhân.
- Không download voice.
- Chạy subprocess với argument list, không shell string.
- Capture stderr và return code.
- Có functional timeout nhưng không benchmark.
- Validate WAV sau synthesis.
- Temp artifact được dọn theo policy an toàn; không xóa file người dùng truyền vào.

## 5. AudioPlayer

```python
class AudioPlayer(Protocol):
    async def play(self, path: Path) -> None: ...
    async def stop(self) -> None: ...
    @property
    def is_playing(self) -> bool: ...
```

`FakeAudioPlayer` phải hỗ trợ deterministic blocking playback bằng injected events, không sleep dài trong unit test.

Player thật có thể dùng subprocess phù hợp OS. Lệnh phải configurable và stop được. Không chọn backend chỉ có `play_and_wait` nhưng không thể stop.

## 6. Audio Arbiter

Public operations gợi ý:

```python
await arbiter.play_voice(wav_path, event_key)
await arbiter.play_urgent(wav_path)
await arbiter.mute_voice()
await arbiter.unmute_voice()
await arbiter.shutdown()
```

State cần quản lý:

- Current voice playback/task.
- Pending voice tối đa nhỏ; default không queue nhiều P2.
- Muted flag.
- Generation/event key để ngăn task cũ resume.
- Lock bảo vệ transition.

Rule:

- Muted → reject voice mới.
- `mute_voice()` → stop current voice + cancel task + purge pending.
- `unmute_voice()` → chỉ cho phép event mới; không resume event cũ.
- Urgent audio preempt voice.
- Hai voice không được chồng nhau.
- Shutdown idempotent.

Không cần sinh beep trong Phase 3; `play_urgent` có thể nhận fixture/preloaded WAV.

## 7. Mute source

### Runtime source

Phase 4 sẽ gọi trực tiếp Audio Arbiter từ frame callback/in-memory `asyncio.Event`.

### FileMuteWatcher cho manual test

Watcher chỉ là adapter test. Dùng một runtime-state file chứa **một** `Layer3_DecisionOutput`, không dùng cả mảng 150 frame làm current state.

Yêu cầu:

- Poll interval configurable, default hợp lý (ví dụ 10–20 ms cho demo).
- Parse Pydantic contract.
- Khi gặp partial/invalid JSON do file đang ghi: retry, không đổi trạng thái sang unmute.
- Phát callback chỉ khi mute value thay đổi.
- Hỗ trợ atomic replace trong helper script/test.
- Stop watcher sạch sẽ.

Không sử dụng watcher làm transport production.

## 8. Tests bắt buộc

### TTS

- Fake nhận đúng warning text.
- Fake tạo WAV hợp lệ.
- Empty text rejected.
- Forced synthesis error typed.
- Invalid/empty WAV rejected.
- Piper thiếu binary/model báo lỗi rõ và smoke test skip hợp lệ.

### Audio Arbiter

- Voice hợp lệ được play.
- Mute trước play → không phát.
- Mute trong play → `stop()` được gọi.
- Mute hai lần idempotent.
- Unmute không resume câu cũ.
- Pending voice bị purge.
- Urgent preempts voice.
- Hai voice không overlap.
- Player error không làm arbiter kẹt state.
- Shutdown stop mọi playback.

### Mute watcher

- False → True phát một callback mute.
- Giá trị không đổi không spam callback.
- Invalid intermediate JSON không unmute.
- Atomic replacement được nhận.
- Stop watcher kết thúc task.

Không đặt wall-clock `<100 ms` làm pytest gate trong phase không benchmark. Test phải chứng minh không có logical audio chunk/task tiếp tục sau khi cancel acknowledgement.

## 9. Manual test bằng cảm nhận

### TTS smoke

Đọc lần lượt:

```text
Chú ý nguy cơ va chạm phía trước.
Chú ý xe đang lệch làn.
Chú ý phương tiện đang nhập làn.
Trời mưa, hãy chú ý khoảng cách phía trước.
Giới hạn tốc độ bốn mươi.
```

Người dùng đánh giá:

- Nghe đúng từ khóa ngay lần đầu.
- Không nhầm dấu/số/trái-phải (nếu có câu test độc lập).
- Không ngắt nhịp kỳ lạ.
- Không quá nhanh hoặc quá nhỏ.

### Interrupt demo

1. Dùng WAV khoảng 10 giây.
2. Start playback.
3. Script tự mute ở giây 2 hoặc terminal khác atomically đổi runtime state.
4. Âm thanh phải dừng và không resume sau unmute.
5. Chạy lặp ít nhất năm lần.
6. Ghi nhận tiếng rè/click/tail nếu có; chưa coi đây là benchmark chính thức.

Trên Docker/AWS headless, chỉ xác nhận process/virtual sink dừng. Việc nghe loa phải chạy trên host có audio device.

## 10. Exit criteria

- Test Phase 1–3 mặc định pass không cần voice/loa.
- Piper smoke có hướng dẫn path rõ và không tự tải artifact.
- Manual interrupt script dùng được.
- Audio Arbiter là chủ sở hữu playback duy nhất.
- Mute purge và không resume được chứng minh bằng test.
- Không full orchestrator/Docker trong phase này.

