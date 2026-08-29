# `layer1_pipeline_v2` — Tầng 1 với YOLOPv2 thay nhánh phân vùng

Bản v2 của [`../layer1_pipeline/`](../layer1_pipeline/). **Chỉ khác đúng một thứ:**
nhánh vùng chạy được + vạch kẻ dùng **YOLOPv2** thay cho `sem_yolo26s`. Mọi thứ
còn lại — detection, biển báo, chiều sâu, ByteTrack, LaneTracker, contract — giữ
nguyên, để so sánh v1/v2 chỉ có một biến thay đổi.

```
video ──> detection_yolo26s    30 Hz ─┐  xe / người / đèn đỏ-vàng-xanh
      ──> sign_traffic_yolo26s  6 Hz ─┤  27 biển báo (conf 0.6)
      ──> YOLOPv2 (chỉ 2 nhánh seg)  ─┼──> Layer1_PerceptionOutput + video
                             10 Hz    │   vùng chạy được + vạch kẻ
      ──> yolo26s-depth        10 Hz ─┘  chiều sâu
                                  │
                         ByteTrack (Tầng 2, thuần numpy)
```

```bash
cd training/layer1_pipeline_v2
/usr/bin/python3.14 run_pipeline.py --source ../../data/test/test_video3.mp4 \
    --frames 900 --start-frame 2600
```

## Bỏ nhánh nhận diện của YOLOPv2 — bỏ được đến đâu

Nhánh detection của YOLOPv2 trùng chức năng với `BEST_detection_bdd7_ep18.pt`, mà
bản của ta hơn hẳn ở đúng thứ dự án cần: **7 class có tách màu đèn giao thông**
(`tl_red`/`tl_yellow`/`tl_green`), còn YOLOPv2 chỉ có một class `car` gộp. Chạy hai
bộ nhận diện song song là trả tiền hai lần cho một việc, rồi lại phải hợp nhất hai
bộ hộp mâu thuẫn nhau.

> ⚠️ **Nói cho chính xác:** `yolopv2.pt` là TorchScript đã **trace** — forward là
> một đồ thị duy nhất trả `(detection, drivable, lane)`. **Không cắt được** các lớp
> tích chập của nhánh detection ra khỏi đồ thị. Cái bỏ được là toàn bộ **hậu xử
> lý**: giải mã anchor + NMS.
>
> | | ms @640, RTX 3060 |
> |---|---:|
> | forward không hậu xử lý | 11.44 |
> | forward + 2 mask *(bản này)* | **12.21** |
> | forward + 2 mask + NMS detection | 13.98 |
>
> Tiết kiệm **1.77 ms/khung (12.7%)**. Có thật, nhưng đúng hơn là *"đã ngừng trả
> tiền hậu xử lý cho nhánh detection"*, không phải *"đã gỡ nhánh detection"*.

## Vì sao thử YOLOPv2

`sem_yolo26s` có `lane_marking` **IoU 0.2868** — đó là nút thắt của toàn bộ việc
trích xuất làn ở v1. YOLOPv2 có nhánh lane line huấn luyện riêng trên BDD100K.

Và nhìn bằng mắt thì **YOLOPv2 thắng rõ về hình dạng vạch kẻ**: nét mảnh, thẳng,
liên tục, hội tụ đúng điểm tụ — trong khi `sem_yolo26s` cho các mảng đỏ vụn, dày
1.35× nhãn thật. Cái giá là **38.96M tham số so với 6.49M**.

## Độ phân giải: 480 chứ không phải 640

| `imgsz` | ms (3060) | pixel drivable | pixel vạch kẻ |
|---:|---:|---:|---:|
| 384 | 6.27 | 15.2% | 6.93% |
| **480** | **9.7** | 16.2% | 6.21% |
| 640 | 11.8 | 16.2% | 6.18% |
| 768 | 14.9 | 16.4% | 5.83% |

Tỉ lệ pixel gần như không đổi từ 480 trở lên, nên 480 là điểm cân bằng: lọt ngân
sách Orin mà chưa mất chi tiết vạch kẻ.

> Hằng số crop `[:, :, 12:372, :]` trong utils gốc của YOLOPv2 **chỉ đúng cho
> `imgsz = 640`** (đầu vào cao 384, đệm 12 hàng mỗi bên). `yolopv2.py` tính biên
> cắt từ chính letterbox nên mọi `imgsz` đều đúng.

## 🚨 Kết quả A/B — và v1 THẮNG trên footage này

Đo trên **ba đoạn khác nhau** của `test_video3.mp4`, mỗi đoạn 250 khung:

| cấu hình | f1200 | f2600 | f4000 | **TB** | dải từ vạch 2 bên |
|---|---:|---:|---:|---:|---:|
| **v1** `sem_yolo26s` @640/30 Hz | 36.8% | 96.8% | 76.0% | **69.9%** | 54% |
| v2 YOLOPv2 @480/10 Hz | 38.8% | 36.0% | 42.0% | 38.9% | 46% |
| v2 YOLOPv2 @384/15 Hz | 28.0% | 32.0% | 43.2% | 34.4% | 40% |

Trên đoạn tốt nhất (f2600), v1 đạt **96.8%, trong đó 87.2% là ĐO THẬT** (chỉ 9.6%
giữ tạm), với 58% dải lấy từ vạch kẻ hai bên và **0% dải phải suy hoàn toàn từ mép
drivable**.

### Vì sao v2 thua dù mặt nạ vạch kẻ đẹp hơn

1. **Chi phí ép hạ tần số.** YOLOPv2 tốn 9.7–14.7 ms so với 3.9 ms của
   `sem_yolo26s`. Muốn lọt ngân sách 33.3 ms thì phải chạy 10 Hz thay vì 30 Hz —
   mà độ phủ làn phụ thuộc tần số rất mạnh (v1: 26% @15 Hz → 47% @30 Hz trên
   cùng đoạn f1200).
2. **Mất `drivable_alternative`.** YOLOPv2 chỉ có **một** class drivable, không
   tách *"làn của tôi"* với *"làn chuyển sang được"*. Ở v1, class `drivable_direct`
   là **làn ego**, nên mép của nó là tiên nghiệm tốt cho biên làn. Ở v2, class
   drivable là **cả mặt đường**, mép của nó thường là mép đường — nhánh dự phòng
   "edge" yếu đi rõ rệt, và gánh nặng dồn hết sang vạch kẻ.
3. Hệ quả: v2 cho **chất lượng cao trên ít khung**, v1 cho **đủ tốt trên nhiều
   khung**. Với Tầng 2, phủ nhiều khung quan trọng hơn.

> ⚠️ **Một sai lầm phương pháp tôi đã mắc và phải sửa:** ban đầu tôi dò tham số
> chỉ trên đoạn f1200 và thấy v2 (38.8%) ngang v1 (36.8%). Hoá ra **f1200 là đoạn
> TỆ NHẤT của v1** — đường rộng, vạch kẻ mờ. Đo thêm hai đoạn thì v1 nhảy lên
> 96.8% và 76.0%. **Một cửa sổ 250–300 khung không đủ để kết luận** về độ phủ làn;
> phương sai giữa các đoạn lớn hơn phương sai giữa hai model.

### Ngân sách khung hình (Orin NX, hệ số 2.06×)

| cấu hình | tổng ms/khung | headroom |
|---|---:|---:|
| v1 `sem_yolo26s` @640/30 Hz | 32.5 | +2.5% |
| **v2 YOLOPv2 @480/10 Hz** | **31.3–32.6** | **+2.1…5.6%** |
| v2 YOLOPv2 @640/10 Hz | 34.8 | −4.4% |
| v2 YOLOPv2 @640/15 Hz | 39.7 | −19.1% |

v2 **chỉ lọt ngân sách ở `imgsz ≤ 480` và ≤ 10 Hz**. Bỏ `yolo26s-depth` khỏi đường
chạy (`--depth-source geometry`) lấy lại thêm ~5 ms — nhưng xem cảnh báo về
intrinsics chưa hiệu chuẩn ở README của v1.

## Nên dùng bản nào

**Dùng v1** cho footage kiểu này (đường Việt Nam, nhiều đoạn rộng, vạch mờ): phủ
gần gấp đôi, rẻ hơn 2.5×, và giữ được `drivable_alternative` mà Cut-in Detection
ở Tầng 2 cần.

**v2 đáng dùng lại khi:** (a) chạy trên đường kẻ vạch rõ và đều — cao tốc, đô thị
có bảo trì vạch; (b) sau khi có phần cứng dư ngân sách để chạy YOLOPv2 ở 30 Hz;
hoặc (c) làm **nguồn nhãn** để fine-tune `lane_marking` cho `sem_yolo26s` — vạch
kẻ của YOLOPv2 sạch hơn hẳn, dùng làm nhãn giả (pseudo-label) thì rẻ hơn gán tay.
Hướng (c) đánh thẳng vào việc số 4 trong phần E của `AWS_EC2_TRAINING_LOG.md`.

## 🐳 Chạy bằng Docker — gửi cho người khác chạy được ngay

Đóng gói để người nhận **không phải cài gì** ngoài Docker, chạy một lệnh là ra
video đã chú giải. Không cần cả repo, không cần nối vào hệ thống 4 tầng.

```bash
cd training/layer1_pipeline_v2
docker compose build
docker compose run --rm pipeline --source /data/test_video3.mp4 --name test_video3
```

Kết quả trên máy chủ, trong `./outputs/`:

| file | nội dung |
|---|---|
| `test_video3_layer1.mp4` | video đã vẽ: vùng chạy được, vạch kẻ, biên làn, bbox + track ID, chiều sâu, **số đọc được trên biển báo** |
| `test_video3_layer1.jsonl` | `Layer1_PerceptionOutput` mỗi khung một dòng |
| `test_video3_layer1_report.json` | latency từng model, ngân sách Orin, thống kê làn/track/OCR |

### Cần chuẩn bị

**① Quyền Docker.** Nếu gặp `permission denied ... docker.sock`:

```bash
sudo usermod -aG docker $USER && newgrp docker
```

**② GPU (khuyến nghị).** Khối `deploy` trong `docker-compose.yml` cần
[nvidia-container-toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html)
trên máy chủ. Kiểm tra:

```bash
docker run --rm --gpus all nvidia/cuda:12.4.0-base-ubuntu22.04 nvidia-smi
```

**Không có GPU vẫn chạy được:** xoá khối `deploy` trong `docker-compose.yml` rồi
thêm `--device cpu` vào lệnh. Chậm hơn nhiều lần — bốn model đều chạy CPU.

**③ Video vào.** `docker-compose.yml` gắn `../../data/test` vào `/data` ở chế độ
chỉ đọc. Video ở chỗ khác thì sửa dòng volume đó, hoặc chạy trực tiếp:

```bash
docker run --rm --gpus all \
  -v /duong/dan/video:/data:ro -v $(pwd)/outputs:/app/outputs \
  roadwatch-layer1-v2:latest --source /data/video.mp4 --name ketqua
```

### Gửi cho người khác

**Gửi kèm mã nguồn** (người nhận tự build): họ cần thư mục này **kèm `weights/`**.
Trọng số bị `.gitignore` chặn nên **không đi theo git** — phải gửi riêng (297 MB).

**Gửi ảnh đã build** (người nhận không cần build, không cần trọng số riêng):

```bash
docker save roadwatch-layer1-v2:latest | gzip > roadwatch-layer1-v2.tar.gz
# máy nhận:
gunzip -c roadwatch-layer1-v2.tar.gz | docker load
```

> ⚠️ Ảnh nặng khoảng **8–9 GB** (base pytorch+CUDA ~7 GB + trọng số 297 MB).
> Cách này đổi dung lượng lấy sự chắc chắn: người nhận không phải cài torch,
> CUDA hay tải trọng số.

### Vì sao chọn base `pytorch/pytorch` chứ không `nvidia/cuda`

Torch + CUDA + cuDNN trong ảnh chính thức đã khớp sẵn với nhau. Tự cài torch lên
`nvidia/cuda` là chỗ hỏng thường gặp nhất: rất dễ kéo nhầm bản **CPU-only** rồi
mất GPU mà **không báo lỗi gì** — chỉ thấy chậm bất thường.

Bộ ghim là `torch 2.6.0+cu124` / `ultralytics 8.4.130` — **bộ đã chạy được trên
EC2 T4 của chính dự án**, không phải bộ mới nhất. Chọn cái đã kiểm chứng.

> `requirements.txt` cố tình **không có `torch`/`torchvision`**: chúng đã nằm
> trong base image, cài lại là kéo về bản CPU-only.

### Đã kiểm những gì

Máy này không chạy được Docker (user không thuộc nhóm `docker`, không có sudo
không mật khẩu), nên tôi kiểm gián tiếp bằng cách **dựng đúng cây thư mục mà
image sẽ có** (`*.py` + `weights/`, không có repo xung quanh) rồi chạy từ đó:

| kiểm tra | kết quả |
|---|---|
| Chạy được khi KHÔNG có repo xung quanh | ✅ không file nào nằm ngoài thư mục |
| Trọng số phân giải từ `weights/` cục bộ | ✅ 4/4 |
| OCR đọc số | ✅ 4 lần gọi → `60` |
| `contracts.py` nạp từ cạnh file | ✅ |
| Payload hợp lệ với `Layer1_PerceptionOutput` | ✅ **2000/2000 khung, 0 lỗi** |

Còn lại **chưa kiểm được**: `docker build` thật (nạp base image, `pip install`),
và khối GPU trong compose. Chạy `docker compose build` một lần là biết.

## Trọng số

| file | MB | |
|---|---:|---|
| `yolopv2.pt` | 156.4 | TorchScript, 38.96M tham số |
| `BEST_detection_bdd7_ep18.pt` | 57.5 | |
| `BEST_signs_vn27_ep21.pt` | 57.7 | |
| `yolo26s-depth.pt` | 25.5 | |
| | **297** | copy thật, không symlink |

`*.pt` nằm trong `.gitignore` nên thư mục này không đi theo repo.

## Bản đồ tệp

```
yolopv2.py        MỚI — bọc YOLOPv2, chỉ lấy 2 nhánh seg, gộp về nhãn của sem_yolo26s
perception.py     sửa: nhánh "semantic" gọi YOLOPv2 thay Ultralytics
run_pipeline.py   sửa: mặc định imgsz-sem 480, hz-sem 10
lanes.py          giống v1 (yolopv2.py đã gộp về đúng không gian nhãn)
tracking.py       giống v1 — ByteTrack thuần numpy
scene.py render.py  giống v1
```

Chi tiết thuật toán trích xuất làn và ByteTrack: xem
[README của v1](../layer1_pipeline/README.md) — v2 không đổi phần đó.
