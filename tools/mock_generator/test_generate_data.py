import json
import os
from generate_data import (
    MOT_LOW_CONFIDENCE_FRAMES,
    MOT_PRIMARY_MISSING_INTERVALS,
    generate_approaching_car_scenario,
    generate_multi_object_tracking_scenario,
)

def test_approaching_logic():
    print("Bắt đầu chạy Test Case kiểm tra Dữ liệu Mock...")
    # Tạo 150 frame (5 giây) với khoảng cách bắt đầu là 60 mét
    data = generate_approaching_car_scenario(num_frames=150, start_depth=60.0)
    
    assert len(data) == 150, "Lỗi: Số lượng frame không khớp"
    
    prev_z = float('inf')
    prev_bbox_area = 0
    prev_timestamp = 0.0
    
    for i, frame in enumerate(data):
        # Kiểm tra contract bắt buộc phải có Scene Understanding
        assert "scene_understanding" in frame, f"Lỗi ở frame {i}: Thiếu scene_understanding"
        assert "weather" in frame["scene_understanding"], f"Lỗi ở frame {i}: Thiếu weather"
        
        car = frame["objects"][0]
        
        # 1. Thời gian phải tăng dần
        if i > 0:
            assert frame["frame_metadata"]["timestamp"] > prev_timestamp, "Lỗi logic: Thời gian không tăng dần"
        prev_timestamp = frame["frame_metadata"]["timestamp"]
        
        # 2. Khoảng cách Z phải giảm dần theo thời gian (Xe tiến lại gần)
        if i > 0:
            assert car["depth_z"] < prev_z, "Lỗi logic: Khoảng cách Z không giảm"
        prev_z = car["depth_z"]
        
        # 3. Diện tích Bbox phải tăng dần (Nhìn xe to lên)
        w = car["bbox"][2] - car["bbox"][0]
        h = car["bbox"][3] - car["bbox"][1]
        area = w * h
        if i > 0:
            assert area > prev_bbox_area, "Lỗi logic: Xe tiến lại gần nhưng Bbox không to lên"
        prev_bbox_area = area
        
    print("✅ Passed: Test logic xe tiến lại gần (Z giảm dần, Bbox to dần) hoàn toàn chính xác!")
    print("✅ Passed: Data Contract hợp lệ, đã bổ sung scene_understanding.")


def test_multi_object_tracking_scenario():
    data = generate_multi_object_tracking_scenario(start_timestamp=1_700_000_000.0)

    assert len(data) == 240
    assert all(
        frame["frame_metadata"]["frame_id"] == index
        for index, frame in enumerate(data, start=1)
    )

    # Xe thứ hai đi vào ở frame 21 và đã đi ra sau frame 99.
    assert len(data[19]["objects"]) == 1
    assert len(data[20]["objects"]) == 2
    assert len(data[98]["objects"]) == 2
    assert len(data[99]["objects"]) == 1

    # Hai bbox gần như trùng nhau khi hai xe giao nhau.
    crossing_objects = data[64]["objects"]
    crossing_centers = [
        (obj["bbox"][0] + obj["bbox"][2]) / 2
        for obj in crossing_objects
    ]
    assert len(crossing_centers) == 2
    assert abs(crossing_centers[0] - crossing_centers[1]) < 10.0

    # Confidence xe thứ hai giảm mạnh rồi phục hồi.
    low_confidences = []
    for frame_id in MOT_LOW_CONFIDENCE_FRAMES:
        low_confidences.append(
            min(obj["confidence"] for obj in data[frame_id - 1]["objects"])
        )
    assert min(low_confidences) == 0.12
    assert data[MOT_LOW_CONFIDENCE_FRAMES[-1]]["objects"][0]["confidence"] >= 0.9

    # Sau khi xe thứ hai rời cảnh, các khoảng mất của xe chính tạo ra đúng
    # 10, 30 và 31 frame hoàn toàn không có detection, rồi xe xuất hiện lại.
    assert [end - start + 1 for start, end in MOT_PRIMARY_MISSING_INTERVALS] == [
        10,
        30,
        31,
    ]
    for start_frame, end_frame in MOT_PRIMARY_MISSING_INTERVALS:
        assert all(
            data[frame_id - 1]["objects"] == []
            for frame_id in range(start_frame, end_frame + 1)
        )
        assert len(data[end_frame]["objects"]) == 1

    # Xe chính rời khỏi cảnh sau frame 229.
    assert len(data[228]["objects"]) == 1
    assert data[229]["objects"] == []

if __name__ == "__main__":
    test_approaching_logic()
