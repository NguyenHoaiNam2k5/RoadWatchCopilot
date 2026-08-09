import json
import os
from generate_data import generate_approaching_car_scenario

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

if __name__ == "__main__":
    test_approaching_logic()
