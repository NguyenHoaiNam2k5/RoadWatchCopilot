# Layer 4 Validation Matrix

File này giúp agent và người nghiệm thu biết test nào tự động, test nào cần artifact, và test nào phải nghe bằng tai.

## 1. Test levels

| Level | Backend | Network | Audio device | Mục tiêu |
|---|---|---|---|---|
| Unit | Fake | Không | Không | Logic thuần, deterministic |
| Integration | Fake + module thật | Không | Không | Ranh giới module/state/cancel |
| Model smoke | llama.cpp local | Không external | Không | GGUF/chat template/tiếng Việt |
| TTS smoke | Piper local | Không | Không bắt buộc | Sinh WAV hợp lệ |
| Manual audio | Piper/player thật | Không | Có | Phát âm và interrupt bằng cảm nhận |
| Docker smoke | CPU sidecar | Internal only | Virtual/file sink | Packaging/offline integration |

## 2. Automated acceptance IDs

### Phase 1

| ID | Acceptance |
|---|---|
| F01 | Load và validate đủ 150 mock frames |
| F02 | Fast replay phát đúng thứ tự |
| G01 | Mock tạo đúng một P2 AlertEvent |
| G02 | Mock tạo đúng một critical transition |
| G03 | P2 repeated không tạo duplicate |
| G04 | P1→P2 không resume trước `none` |
| P01 | Prompt không thêm dữ kiện ngoài contract |
| P02 | Clear/day được prune |
| P03 | Prompt nằm trong injected token budget |

### Phase 2

| ID | Acceptance |
|---|---|
| S01 | Fake SLM valid response |
| S02 | Cancel trước/trong generate được xử lý |
| S03 | Backend unavailable/timeout có typed result |
| O01 | Valid warning accepted |
| O02 | Invalid/forbidden/too-long warning fallback |
| O03 | Muted/expired warning drop, không fallback |
| O04 | Unsupported object/position không được spoken |

### Phase 3

| ID | Acceptance |
|---|---|
| T01 | Fake TTS sinh WAV/fixture hợp lệ |
| T02 | Piper missing artifact báo lỗi rõ hoặc skip smoke |
| A01 | Mute stop current voice |
| A02 | Mute purge pending voice |
| A03 | Unmute không resume câu cũ |
| A04 | Urgent preempts voice |
| A05 | Hai voice không overlap |
| M01 | File watcher chịu được invalid intermediate JSON |

### Phase 4

| ID | Acceptance |
|---|---|
| E01 | Full mock all-fake chạy end-to-end |
| E02 | Critical trong SLM wait không tạo TTS |
| E03 | Critical trong playback stop voice |
| E04 | Invalid SLM đi qua fallback |
| E05 | Expired warning bị drop |
| C01 | CLI commands tồn tại và help chạy được |
| D01 | Docker CPU local build/start được khi artifact có sẵn |
| D02 | Offline/internal-network smoke không gọi cloud |

## 3. Manual acceptance checklist

### Nội dung

- [ ] Câu FCW/LDW/Cut-in hiểu được ngay lần đầu.
- [ ] Không có object hoặc trái/phải khi contract không cung cấp.
- [ ] Không quá 12 từ.
- [ ] Không ám chỉ hệ thống tự phanh/đánh lái.
- [ ] Raw model output và final spoken output được log riêng.
- [ ] Fallback nghe tự nhiên và nhất quán.

### Alert fatigue

- [ ] 45 P2 frame trong mock chỉ tạo tối đa một voice.
- [ ] P2 không được đọc lại từng frame.
- [ ] Event cũ không resume sau critical.
- [ ] Không có hai voice chồng nhau.

### TTS

- [ ] Các từ khóa cảnh báo phát âm rõ.
- [ ] Các số mẫu được đọc đúng.
- [ ] Âm lượng/tốc độ phù hợp.
- [ ] Không có khoảng nghỉ khó hiểu.

### Interrupt

- [ ] WAV 10 giây bị dừng khi mute ở giây 2.
- [ ] Không resume sau unmute.
- [ ] Urgent fixture chiếm loa sau stop voice.
- [ ] Lặp năm lần không gặp deadlock hoặc audio overlap.

### Offline

- [ ] Model/voice đã được pre-stage local.
- [ ] Tắt/chặn outbound network.
- [ ] llama.cpp vẫn sinh output.
- [ ] Piper vẫn sinh WAV.
- [ ] Không có cloud fallback.

## 4. Những gì không được gọi là pass trong kế hoạch này

- Một lần chạy nhanh không chứng minh TTFT P95.
- Process stop không chứng minh loa vật lý im dưới 100 ms.
- Docker x86 CPU không chứng minh AWS G5g/Jetson performance.
- Một câu nghe hay không chứng minh chất lượng tiếng Việt tổng thể.
- SLM summary không chứng minh một warning là false positive nếu không có ground truth/HITL.

Các mục đó cần benchmark/evaluation plan riêng sau khi Layer 4 chức năng đã ổn định.

