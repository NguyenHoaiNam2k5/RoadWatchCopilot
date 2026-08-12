# Phase 2 — Local SLM and Output Guard

## Prompt cho chat mới

> Hãy triển khai Phase 2 của RoadWatch Layer 4 theo `edge_agent/src/layer4/02_LOCAL_SLM_GUARD.md`. Đọc toàn bộ Markdown trong thư mục layer4 và kiểm tra code/test Phase 1 trước. Chỉ làm Local SLM backend không streaming, fake backend, llama.cpp local integration, Output Guard và template fallback. Không làm TTS/audio/Docker end-to-end. Không sửa contract L3. Test mặc định phải pass khi không có model; model thật là opt-in qua path/config và không được tải nếu chưa được phép.

## 1. Prerequisite

Phase 1 đã cung cấp:

- `AlertEvent`
- `EventGate`
- `generate_prompt`
- test mock/frame transition

Trước khi code, chạy test Phase 1. Nếu fail, sửa regression tối thiểu trước.

## 2. Outcome

Sau phase này:

- Có protocol `SLMBackend`.
- Fake backend chạy deterministic trong test.
- Có adapter local llama.cpp, mặc định ưu tiên `llama-server` sidecar/local process.
- Không streaming; trả một `warning_text` hoàn chỉnh.
- Có cancel/discard semantics.
- Có Output Guard và deterministic fallback.
- Model thật có smoke test opt-in; thiếu model không làm test mặc định fail.

## 3. File được phép tạo/sửa

```text
edge_agent/src/layer4/slm_backend.py
edge_agent/src/layer4/output_guard.py
edge_agent/src/layer4/templates.py
edge_agent/src/layer4/config.py
edge_agent/src/layer4/models.py
edge_agent/tests/layer4/test_slm_backend.py
edge_agent/tests/layer4/test_output_guard.py
edge_agent/tests/layer4/test_prompt_slm_guard.py
edge_agent/scripts/run_slm_smoke.py
```

Có thể sửa Phase 1 API nếu cần để inject tokenizer, nhưng phải giữ test Phase 1 pass.

## 4. SLM interface

API bắt buộc về semantics:

```python
class SLMBackend(Protocol):
    async def generate(
        self,
        prompt: str,
        cancel_event: asyncio.Event,
    ) -> str: ...
```

Exception nên phân loại tối thiểu:

```text
SLMUnavailableError
SLMTimeoutError
SLMCancelledError
SLMInvalidResponseError
```

Orchestrator Phase 4 không phụ thuộc implementation cụ thể.

## 5. Fake backend

Fake backend phải hỗ trợ:

- Mapping event/prompt sang câu cố định.
- Artificial wait bằng injectable sleeper để test cancel.
- Forced empty/invalid/error mode.
- Không dùng network.

Không parse prompt bằng heuristic quá phức tạp; test có thể cấu hình response trực tiếp.

## 6. llama.cpp integration

Default đề xuất: local `llama-server` và HTTP trên private/local network. Đây không phải external cloud API.

Config gợi ý:

```text
SLM_BACKEND=llama_server
SLM_BASE_URL=http://127.0.0.1:8080 hoặc http://llama:8080
SLM_MAX_OUTPUT_TOKENS=32
SLM_TEMPERATURE=0.1
SLM_REQUEST_TIMEOUT_SECONDS=<functional timeout, không dùng làm benchmark>
```

Yêu cầu:

- Request `stream=false`.
- Không hard-code model path trong source.
- Model được server load từ volume/path bên ngoài Git.
- Không tự download model.
- Parse response chặt chẽ; reject missing/empty content.
- Nếu cancel trước request: không gọi server.
- Nếu cancel trong request: cancel client task/đóng request nếu có thể.
- Nếu backend không dừng compute ngay, result phải bị discard khi trả về.
- Không retry vô hạn.
- Không fallback sang cloud.

Nếu rubric bắt buộc `llama-cpp-python` in-process, thêm adapter thứ hai phía sau cùng protocol; không thay Output Guard/Event Gate. Không triển khai cả hai chỉ để tăng scope nếu không cần.

## 7. Token counting thật

Khi backend/model cung cấp tokenizer hoặc tokenization endpoint:

- Đếm full rendered prompt/chat template.
- Assert không vượt 100 token trong model smoke test.
- Nếu không có tokenizer ở Edge Agent, llama-server adapter có thể cung cấp một `TokenCounter` riêng hoặc dùng endpoint tương ứng của version được pin.
- Simple counter của Phase 1 chỉ là unit-test double, không được ghi nhận như kết quả tokenizer thật.

## 8. Output Guard

Model đầu vào:

```python
class GuardDecision:
    action: Literal["accept", "fallback", "drop"]
    text: str | None
    reason: str
```

API:

```python
def guard_warning(
    warning_text: str,
    event: AlertEvent,
    *,
    muted: bool,
    now_monotonic: float,
    max_words: int = 12,
) -> GuardDecision: ...
```

Thứ tự kiểm tra:

1. Nếu muted → drop.
2. Nếu expired → drop.
3. Normalize whitespace/Unicode an toàn.
4. Reject empty/control characters/multiple lines.
5. Chỉ một câu ngắn.
6. Không quá 12 từ theo word-count rule được document/test.
7. Không chứa tuyên bố tự điều khiển.
8. Không thêm dữ kiện rõ ràng không tồn tại trong current contract.
9. Valid → accept; invalid → fallback theo event.

Forbidden examples:

```text
tự động phanh
hệ thống sẽ phanh
tôi sẽ phanh
tự đánh lái
tôi sẽ đánh lái
đã an toàn
chắc chắn an toàn
không cần chú ý
```

Vì contract không có object/position, output như `xe máy bên phải` phải fallback. Không cần xây NLP semantic checker hoàn hảo; dùng allow/deny rules rõ ràng, test được, và prompt constraints.

## 9. Templates

Một nguồn duy nhất trong `templates.py`:

```text
FCW    → Chú ý nguy cơ va chạm phía trước.
LDW    → Chú ý xe đang lệch làn.
Cut-in → Chú ý phương tiện đang nhập làn.
```

Template cũng dùng khi SLM unavailable/timeout/invalid, miễn event còn hiệu lực và không muted. `none` không có template.

## 10. Tests bắt buộc

### Fake/backend

- Fake trả warning hợp lệ.
- Cancel trước generate.
- Cancel trong artificial wait.
- Empty/malformed response typed error.
- Timeout/unavailable không crash caller.
- llama adapter không gọi network ngoài configured base URL.
- Test mặc định không cần model.

### Guard

- Valid one-sentence warning accepted.
- Empty → fallback.
- Multiple lines/sentences → fallback.
- Quá 12 từ → fallback.
- Forbidden autonomous phrase → fallback.
- Unsupported object/left/right → fallback.
- Muted → drop, không fallback.
- Expired → drop, không fallback.
- Unknown event handled defensively.
- Whitespace/Unicode normalization deterministic.

### Prompt → SLM → Guard integration

- Fake valid → accept.
- Fake invalid → fallback.
- Cancel after generate but before guard → drop.
- FCW/LDW/Cut-in đều có deterministic outcome.

### Model smoke opt-in

Chỉ chạy khi env/path/server có sẵn:

- Model sinh non-empty Vietnamese warning.
- Full prompt ≤100 model tokens.
- Network outbound không cần thiết.
- Warning được guard thành accept/fallback/drop rõ ràng.

Không assert TTFT hoặc token/s.

## 11. Exit criteria

- Test Phase 1 và Phase 2 mặc định pass không cần model.
- Có script smoke model thật và hướng dẫn env/path.
- Không raw SLM output nào được coi là ready-for-TTS nếu chưa qua guard.
- Không streaming.
- Không cloud fallback.
- Không TTS/audio code trong phase này.

