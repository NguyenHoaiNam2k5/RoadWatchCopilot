# `layer1_pipeline` — Tầng 1 hợp nhất

Bốn model đã train chạy **tuần tự** thành đúng một Tầng 1 như `docs/ARCHITECTURE.md`.
Vào: 1 video. Ra: `Layer1_PerceptionOutput` (JSONL, theo `edge_agent/src/contracts.py`)
+ 1 video vẽ đầy đủ vùng chạy được, vạch kẻ, biên làn, bbox, chiều sâu.

```
video ──> detection_yolo26s    30 Hz ─┐  xe / người / đèn đỏ-vàng-xanh
      ──> sign_traffic_yolo26s  6 Hz ─┤  27 biển báo (conf 0.6)
      ──> sem_yolo26s          15 Hz ─┼──> Layer1_PerceptionOutput + video
      ──> yolo26s-depth        10 Hz ─┘  chiều sâu
```

## Chạy

```bash
# BẮT BUỘC /usr/bin/python3.14 — venv edge_agent/.venv không có ultralytics
cd training/layer1_pipeline
/usr/bin/python3.14 run_pipeline.py --source ../../data/test/test_video3.mp4 \
    --frames 900 --start-frame 1200

# Cấu hình cho độ phủ làn cao nhất (xem §"Đánh đổi" bên dưới)
/usr/bin/python3.14 run_pipeline.py --hz-sem 30 --depth-source geometry

# Chỉ số, không xuất video
/usr/bin/python3.14 run_pipeline.py --no-video
```

Đầu ra trong `outputs/`: `<tên>_layer1.jsonl`, `<tên>_layer1.mp4`, `<tên>_layer1_report.json`.

## Phạm vi

Tầng 1 đầy đủ, **cộng phần liên kết dữ liệu của Tầng 2** (ByteTrack — xem mục dưới).
Chưa có TTC, chưa có ma trận quyết định: TTC cần **hiệu chuẩn intrinsics camera**
chưa làm, nên xuất `Layer2_KinematicsOutput` lúc này là **bịa số**. Bám vết thì
không cần hiệu chuẩn nên làm được ngay.

## Trích xuất làn — phần khó nhất

`sem_yolo26s` cho mặt nạ pixel; Tầng 2 cần **đường cong**. Hai class dùng được có
chất lượng rất khác nhau, và điều đó quyết định toàn bộ thiết kế:

| class | IoU | dùng làm gì |
|---|---:|---|
| `drivable_direct` | 0.7312 | **không phải "làn"** — nó trả lời *"tôi được đi vào đâu"*. Trên đường rộng nó phủ nhiều làn |
| `lane_marking` | 0.2868 | thứ **duy nhất** định nghĩa được làn, nhưng recall chỉ 0.53 và vẽ dày 1.35× |

### Bốn quyết định, mỗi cái đến từ một phép đo

**① Neo vào xe, không lấy vệt drivable dài nhất.** Bản đầu lấy vệt `drivable_direct`
dài nhất mỗi hàng → trên đường rộng nó ôm trọn mặt đường rồi trả về **mép đường**,
và đường khớp phình thành hình quả bóng. Bản này bám làn chứa trục quang camera.

**② Tách "tâm làn" khỏi "bề rộng làn".** Đây là điểm mấu chốt:

* *Tâm làn* liên tục giữa các khung → **seed từ khung trước**. Neo cứng vào `w/2`
  là sai: đo được tâm làn lệch trục ảnh ~108 px, đủ đẩy biên phải ra ngoài cửa sổ.
* *Bề rộng* thì **KHÔNG được seed**. Cho nó tự cập nhật tạo vòng tự củng cố: một
  khung ước lượng rộng quá → mở rộng cửa sổ → bắt phải mép làn bên → càng rộng
  hơn. Đo được bề rộng trung vị trôi từ 4.1 m lên **7.5 m**.

**③ Cổng hợp lý bằng MÉT, không bằng % khung hình.** Theo phối cảnh mặt phẳng,
bề rộng làn tính bằng pixel là

```
w_px(y) ≈ (W_làn / H_camera) · (y − y_chân_trời)
```

Tiêu cự triệt tiêu — chỉ cần đường chân trời. Đảo lại công thức là ra **bề rộng
làn bằng mét**, rồi loại nếu ngoài khoảng 2.2–5.5 m. Cổng cũ *"làn không được rộng
quá 80% khung hình"* **sai về vật lý**: ở đáy khung hình làn thật sự chiếm gần hết
bề ngang ảnh.

**④ Lọc vạch kẻ nằm ngang.** Vạch kẻ thật, nhìn theo phối cảnh, gần **thẳng đứng** —
hàng quét cắt qua chỉ cho vệt ngắn. `sem_yolo26s` hay gán `lane_marking` cho rìa xa
của vùng chạy được, tạo một dải ngang vắt hết bề ngang ảnh. Loại theo độ dài vệt.

### Giữ tạm khi mất làn

`lane_marking` recall 0.53 nên nhiều khung mất biên. Xe **không thể đổi làn trong
0.4 giây**, nên khung hỏng vẫn trả kết quả tốt gần nhất, tối đa 12 lần cập nhật.
Hết hạn giữ thì trả rỗng — ở ngã tư thì đúng là **không có làn**, và trả rỗng mới
là câu trả lời đúng. Trường `held` cho Tầng 2 biết đây là đo thật hay giữ tạm.

> Trong ADAS, một làn sai tệ hơn hẳn không có làn — cùng lập luận đã dùng để chọn
> `conf = 0.6` cho model biển báo.

### Kết quả (300 khung `test_video3.mp4` từ frame 1200)

| phiên bản | độ phủ làn | bề rộng trung vị | p05–p95 |
|---|---:|---:|---|
| v0 — mép drivable dài nhất | 30.7% | — | phình thành mép đường, **độ phủ giả** |
| v1 — neo `w/2` + tiên nghiệm | 35.0% | 4.08 m | tâm làn không ở `w/2` |
| v2 — chỉ vạch kẻ | 7.0% | 3.50 m | recall 0.53, quá chặt |
| v3 — seed cả bề rộng | 19.3% | 5.36 m | vòng tự củng cố |
| **v4 — seed tâm, bề rộng hình học, có giữ tạm** | **47.3%** | **4.27 m** | **3.28–4.98 m** |

Phân bố bề rộng siết từ `[3.3, 13.6] m` về `[3.3, 5.0] m` là bằng chứng mạnh nhất
rằng bộ bám đã khoá vào **một làn xe thật**, không nhảy lung tung.

## Đánh đổi: tần số semantic ↔ ngân sách khung hình

| cấu hình | độ phủ làn | ngân sách Orin NX | headroom |
|---|---:|---:|---:|
| sem 15 Hz + depth model *(mặc định)* | 26.0% | 29.0 ms | ~13% |
| sem 30 Hz + depth model | 47.3% | 31.8 ms | **4.6%** |
| sem 30 Hz + depth hình học | 47.3% | **29.2 ms** | **12.2%** |

Hàng cuối là phương án `LAYER1_MODEL_PLAN.md` §1 khuyến nghị (bỏ `yolo26s-depth`
khỏi đường chạy real-time) — **gần gấp đôi độ phủ làn mà vẫn đủ headroom nhiệt**.

> ⚠️ **Nhưng chưa dùng được ngay.** Đo thật với `--depth-source geometry`: chỉ 45%
> vật thể có chiều sâu và trung vị 33.1 m — quá xa cho cảnh đường phố. Công thức
> hình học phân kỳ ở đường chân trời (vật cách chân trời 1–2 px cho ra hàng trăm
> mét) và **intrinsics camera chưa hiệu chuẩn**. Vượt `--max-depth-m` thì trả
> `0.0` = *không biết*, chứ không trả một con số bịa.
>
> → **Hiệu chuẩn intrinsics trước, rồi mới bật `geometry`.** Đó cũng là việc số 5
> trong `AWS_EC2_TRAINING_LOG.md` phần E.

## Tầng 2 — chống nhấp nháy (ByteTrack)

### Bệnh

Đo trên 300 khung, model chạy độc lập từng khung, không có trí nhớ thời gian:

| nhóm vật thể | tỉ lệ biến mất ở khung kế |
|---|---:|
| gần (>90px) | 5.5% |
| trung (40–90px) | 26.7% |
| **xa (<40px)** | **31.6%** |

**Đây KHÔNG phải model kém.** Model thật sự thấy vật ở conf 0.26 khung này rồi
0.24 khung sau. Lỗi là ta bắt nó ra **quyết định cứng trên từng khung độc lập** —
đặt ngưỡng ở đâu cũng sẽ có vật nằm sát ngưỡng đó. **Train lại không chữa được**;
model tốt hơn chỉ dịch ngưỡng đi một chút.

### Thuốc

`tracking.py` — ByteTrack thuần numpy, ba cơ chế:

1. **Liên kết hai tầng.** Tầng 1 ghép track với detection điểm cao; tầng 2 lấy
   chính những detection **điểm thấp (0.10–0.45) thường bị vứt** để nuôi track đã
   có (không sinh track mới từ chúng). Xe tụt conf 0.15 vẫn giữ được track.
2. **Kalman + coasting.** Mất dấu thật thì vẫn dự đoán vị trí thêm `max_age` khung.
   Làm mượt luôn toạ độ, trị box rung.
3. **Xác nhận track.** Phải thấy `min_hits` khung mới hiển thị → diệt nhiễu 1 khung.

> **Nghịch lý:** có tracker rồi thì phải **HẠ** `conf` detector xuống 0.10, không
> phải nâng. Lọc theo *thời gian* tốt hơn lọc theo *ngưỡng* vì nó không hy sinh
> vật ở xa — mà xe ở xa đúng là thứ TTC cần thấy sớm nhất.

### Kết quả

| nhóm | số track | tuổi thọ TB | track sống ≤3 khung | có lỗ hổng |
|---|---:|---:|---:|---:|
| gần | 11 | 110.5 khung | **0%** | 0 |
| trung | 22 | 65.7 | **0%** | 0 |
| xa | 29 | 71.1 | **0%** | 0 |
| tất cả | **62** | **76.2** | **0%** | **0** |

> ⚠️ **Thước đo cũ sai.** Ban đầu tôi đo "IoU > 0.5 với hộp cùng class ở khung kế"
> và ra 31.3% cho vật xa kể cả khi đã bật tracker — nhưng thước đo đó **hỏng với
> vật nhỏ**: hộp 20 px dịch 8 px đã tụt IoU xuống ~0.4 dù bám hoàn hảo. Có tracker
> rồi thì thước đo đúng là **track có sống liên tục không**, và theo nó thì
> **0% track sống ≤3 khung, 0 track có lỗ hổng**.

### Vì sao `max_age = 15` chứ không phải 30 (mặc định ByteTrack)

| `max_age` | `min_hits` | track | tuổi TB | ≤3 khung | hộp/khung | **coasting** |
|---:|---:|---:|---:|---:|---:|---:|
| 8 | 3 | 62 | 69.0 | 0% | 14.3 | 17.6% |
| **15** | **3** | **62** | **76.2** | **0%** | **15.7** | **25.1%** |
| 30 | 3 | 62 | 90.8 | 0% | 18.8 | 36.7% |

Số track và tỉ lệ track ngắn **không đổi** ở cả ba mức — chống nhấp nháy đã xong
ở mọi cấu hình. Cái `max_age` mua thêm gần như **toàn là thời gian coasting**, tức
hộp Kalman đoán chứ không phải quan sát thật. Trong ADAS, một hộp ma trụ lại 1
giây có thể kích FCW giả. `min_hits = 3` loại thêm 11/73 track chỉ sống 1–2 khung,
đổi lấy trễ 100 ms trước khi báo vật thể mới.

Hộp đang coasting được vẽ **nét đứt + dấu `~`**, và mang cờ `coasted` trong
`extra_info` để Tầng 3 tự quyết có tin hay không.

### Chi phí

**0.398 ms/khung** CPU (p95 0.551), ~0.8 ms quy đổi sang Orin — chiếm 27% của 3.0 ms
mà ngân sách đã dành cho cả Tầng 2+3. `track_id` nằm trong `extra_info` chứ không
phải trường riêng: contract Tầng 1 dùng `RawObjectDetection`, `AssociatedObject` mới
là của Tầng 2 — để ở đây thì payload vẫn hợp lệ mà Tầng 2 vẫn nhận được thứ nó cần.

> **Không bám biển báo.** Biển đứng yên so với thế giới và ngưỡng của nó là 0.6 vì
> false positive ở đó đi thẳng tới tài xế. Hai model, hai logic ngưỡng khác nhau.

## `scene_understanding` là HEURISTIC, không phải model

Không model nào trong bốn model xuất trường này, nhưng contract bắt buộc có. Đúng
chỗ của nó là **Tầng 4**. Điều kiện chiếu sáng suy từ độ sáng thì đáng tin; **mưa
thì heuristic một khung hình không nhận ra được**, nên nhánh `rainy` chỉ bật khi
ép bằng `--weather rainy`. Đoán bừa còn tệ hơn không đoán: Tầng 4 sẽ nới ngưỡng
TTC dựa trên trường này.

## Kiểm tra contract

`run_pipeline.py` tự nạp `Layer1_PerceptionOutput` từ `edge_agent/src/contracts.py`
và validate mỗi khung — **nếu có pydantic**. `python3.14` không có pydantic (chỉ
`edge_agent/.venv` có, nhưng venv đó lại không có ultralytics), nên mặc định phần
này bị bỏ qua và báo cáo ghi rõ. Cấu trúc JSON vẫn đúng contract theo cách dựng.

## Bẫy môi trường

| | |
|---|---|
| Python | **BẮT BUỘC** `/usr/bin/python3.14`; `edge_agent/.venv` không có ultralytics |
| pydantic | không có trong python3.14 → bỏ qua validate |
| `sys.path` | script chạy trực tiếp đưa thư mục của nó lên đầu `sys.path` — **đừng đặt file tên trùng module chuẩn** (`inspect.py`, `types.py`…) cạnh script, `import torch` sẽ chết |

## Trọng số

Bốn file `.pt` nằm ngay trong [`weights/`](weights/) — **copy thật, không symlink**,
nên cả thư mục tự chứa và bê đi máy khác vẫn chạy.

| file | MB | train ở |
|---|---:|---|
| `BEST_detection_bdd7_ep18.pt` | 57.5 | `training/detection_yolo26s/` |
| `BEST_signs_vn27_ep21.pt` | 57.7 | `training/head_traffic_signs_yolo26/` |
| `BEST_sem_bdd4_ep13.pt` | 37.4 | `training/sem_yolo26s/` |
| `yolo26s-depth.pt` | 25.5 | pretrain, không train lại |
| | **178** | |

`*.pt` nằm trong `.gitignore` nên thư mục này **không đi theo repo**. `perception.py`
ưu tiên bản cục bộ và **tự quay về nơi train** nếu chưa copy — người clone mới chạy
được ngay thay vì gặp lỗi thiếu file. Muốn copy lại:

```bash
/usr/bin/python3.14 -c "
import sys; sys.path.insert(0,'.')
import shutil; from pathlib import Path
from perception import _SOURCE, LOCAL_WEIGHTS
LOCAL_WEIGHTS.mkdir(exist_ok=True)
[shutil.copy2(v, LOCAL_WEIGHTS / v.name) for v in _SOURCE.values()]"
```

> 178 MB là vì ba file `BEST_*` vẫn còn **optimizer state** (dùng để train tiếp).
> Chỉ suy luận thì `strip_optimizer` cắt còn ~60 MB mà trọng số **không đổi một bit** —
> đã kiểm trên bản detection: `BEST_detection_bdd7_ep18_stripped.pt` (19.4 MB) có
> `weight_md5` trùng khít bản 57.5 MB.

## Bản đồ tệp

```
run_pipeline.py   CLI, vòng lặp khung hình, lắp contract, báo cáo
perception.py     4 model YOLO26 chạy tuần tự + lịch tần số + đo latency
lanes.py          mặt nạ -> hình học làn: trace, cổng theo mét, LaneTracker
tracking.py       Tầng 2: ByteTrack hai tầng + Kalman, thuần numpy
scene.py          heuristic thời tiết / chiếu sáng + làm mượt
render.py         vẽ mask, hành lang làn, bbox, HUD
weights/          4 file .pt (copy thật) — xem §Trọng số
outputs/          jsonl + mp4 + report.json
```
