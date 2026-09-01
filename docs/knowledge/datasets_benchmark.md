# RoadWatch Datasets và Benchmark Plan

Danh sách dưới đây được chuẩn hóa theo RoadWatch hiện tại. Tên dataset chỉ là
nguồn tham khảo cho training/evaluation; mọi claim phải có manifest, license,
split và kết quả chạy thực tế.

## 1. Object detection

| Nguồn | Vai trò | Trạng thái |
|---|---|---|
| COCO road-user classes | Baseline person/bicycle/motorcycle/car/bus/truck | Taxonomy baseline |
| BDD100K YOLO format | Giao thông đô thị, nhiều xe và người | Dùng cho fine-tune/evaluation |
| DAWN | Điều kiện thời tiết xấu | Dùng có kiểm soát, phải remap taxonomy |
| BARD Vehicle Detection | Vehicle domain khác | Cách ly đến khi kiểm tra taxonomy/license |
| Video target-domain Việt Nam | Night/rain/dense traffic/crossing | Locked replay và pseudo-label review |

Metric bắt buộc: precision, recall, mAP50, mAP50-95 theo class, confusion matrix,
critical event recall, false alerts/phút và latency P95.

## 2. Traffic signs

Traffic-sign detector Việt Nam và speed-digit classifier cần đánh giá theo:

- class precision/recall/mAP;
- temporal continuity;
- speed value accuracy;
- multi-sign arbitration;
- lane relevance và orientation;
- negative windows không có biển.

Không phát TTS từ một frame đơn lẻ. Biển mâu thuẫn phải vào ambiguity/HUD-only.

## 3. Lane và drivable area

| Nguồn/model | Dùng để đo |
|---|---|
| YOLOP | Baseline lane mask + drivable area |
| UFLDv2 ResNet-18 | Candidate lane geometry, cần lane-count/boundary labels |
| TwinLiteNet+ Medium | Candidate nhẹ cho lane/drivable segmentation |
| TuSimple/CULane-style data | Pretraining/reference, không đại diện đầy đủ Việt Nam |
| Lane review queue RoadWatch | Ground truth target-domain, night/rain/multi-lane |

Metric: lane-count accuracy, boundary F1, boundary jitter, lane quality,
LDW precision/recall, false LDW/phút và latency/FPS theo condition slice.

## 4. Tracking và hành vi

- MOT17/VisDrone: tham khảo MOTA/IDF1 và occlusion handling.
- Dashcam Accident/HDD/CARLA scenarios: tham khảo cut-in/lead-braking;
  phải kiểm tra license và khác biệt camera geometry trước khi dùng.
- Fallen rider: taxonomy `upright`, `falling`, `fallen_in_path`,
  `fallen_outside_path`, `hard_negative`; không trộn nhãn vào person/motorcycle
  nếu chưa có event annotation.

## 5. Distance/TTC

KITTI/CARLA có thể dùng để kiểm chứng công thức và simulator, nhưng camera
monocular RoadWatch hiện chưa có calibration/CAN. Runtime chỉ phát image-space
closing/path-conflict evidence và phải đánh dấu `estimated`.

## 6. Quy tắc dữ liệu

1. Không để cùng một đoạn video xuất hiện ở train và test.
2. Remap class ID về taxonomy RoadWatch trước khi train.
3. Lưu license, source URL, checksum, class distribution và manifest.
4. Human review trước khi biến pseudo-label thành ground truth.
5. Candidate chỉ được promote sau event regression; mAP tăng đơn lẻ chưa đủ.
