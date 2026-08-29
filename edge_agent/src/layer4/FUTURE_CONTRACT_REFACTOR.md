# Future L3 → L4 Contract Refactor

Tài liệu này chỉ ghi đề xuất cho lần refactor sau. **Không triển khai hoặc yêu cầu L3 thay đổi trong bốn phase hiện tại.**

## Mục tiêu refactor

Mở thêm use case có giá trị UX rõ ràng mà không truyền raw perception hoặc chạy thêm model chỉ để phục vụ SLM.

## Nhóm field ưu tiên cao

### 1. Stable event identity

```json
{
  "event_id": "fcw-track-17",
  "event_phase": "started",
  "valid_for_ms": 1200
}
```

Giá trị:

- Dedupe chính xác.
- Episode analytics.
- Bỏ stale warning.
- Phân biệt hai hazard liên tiếp.

Nguồn: track ID/state mà L2/L3 thường đã có; compute bổ sung thấp.

### 2. Candidate events đã qua rule

```json
{
  "primary_event_id": "fcw-track-17",
  "candidate_events": [
    {
      "event_id": "fcw-track-17",
      "event_type": "FCW",
      "priority_level": 2,
      "speech_eligible": true
    }
  ]
}
```

Giá trị:

- Rule vẫn có quyền quyết định.
- L4 chỉ gộp các P2 được cấp quyền.
- Có thể gọi SLM khi có từ hai candidate cần semantic compression.

### 3. Object summary nhẹ

```json
{
  "track_id": 17,
  "class_name": "motorcycle",
  "relative_position": "front_right"
}
```

Giá trị: câu nói cho tài xế biết cần chú ý vật thể nào và ở đâu.

Không gửi bbox/trajectory/depth map xuống L4 nếu chỉ cần câu nói.

### 4. Intent do rule cấp

```json
{
  "speech_intent": "KEEP_SAFE_DISTANCE"
}
```

Giá trị: L3 kiểm soát semantics; SLM không tự phát minh hành động.

### 5. TTC quality, không tạo confidence giả

```json
{
  "ttc_s": 2.0,
  "ttc_quality": "medium"
}
```

Nếu chưa có calibration/ground truth, dùng `unknown` hoặc `null`; không biến detector confidence thành TTC confidence.

## Nhóm field observability tùy chọn

```json
{
  "reason_codes": ["TTC_BELOW_THRESHOLD", "OBJECT_IN_EGO_PATH"],
  "suppression_reason": null,
  "perception_health": "degraded"
}
```

Dùng cho dashboard/HITL/post-trip. False-positive analysis vẫn cần ground truth hoặc nhãn con người; SLM không thể tự xác định cảnh báo giả.

## Dữ liệu không nên đưa xuống L4

- Raw frame.
- Depth map.
- Lane arrays/masks.
- Embeddings/tensors.
- Toàn bộ track history.
- Khoảng cách metric nếu video chưa calibration.
- Weather/density nếu phải chạy thêm model có giá trị UX thấp.
- Driver preference lặp trong từng frame; preference nên là config L4 riêng.

## Policy SLM sau refactor

```text
P1/P0                         → rule + beep, không SLM
0 P2 speech-eligible          → im lặng
1 P2 speech-eligible          → template + TTS
2+ mergeable P2              → optional SLM fusion + guard + TTS
post-trip/dashboard           → optional SLM summary
```

Policy này chỉ dùng SLM khi semantic compression đem lại giá trị rõ ràng.

