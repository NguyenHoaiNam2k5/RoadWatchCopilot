"""
RoadWatch Copilot - Mock Data Generator

Sinh dữ liệu giả (Mock Data) Đầu ra Tầng 1 theo kịch bản:
- Kịch bản: Một chiếc xe phía trước đang giảm tốc hoặc xe ta đang đi nhanh hơn, khoảng cách Z giảm dần, bounding box to dần lên.
"""

import os
import json
import time

def generate_approaching_car_scenario(num_frames=30, start_depth=50.0, fps=30):
    scenario_data = []
    
    # Bounding box ban đầu (nhỏ, ở xa)
    # Tọa độ [x1, y1, x2, y2]
    x1, y1, x2, y2 = 400.0, 200.0, 450.0, 250.0
    
    current_depth = start_depth
    current_time = time.time()
    
    for i in range(num_frames):
        # Khoảng cách giảm dần (xe đang tiến lại gần)
        # Giả sử tốc độ tiếp cận (tương đối) là 10m/s (khoảng 36km/h)
        speed = 10.0 
        dt = 1.0 / fps
        current_depth = current_depth - (speed * dt)
        if current_depth < 0.1:
            current_depth = 0.1
            
        # Bbox to dần lên tỷ lệ nghịch với khoảng cách
        # Xe càng gần thì hệ số scale càng lớn
        scale_factor = 1.0 + (start_depth - current_depth) * 0.1
        
        # Tính toán lại tọa độ Bbox để xe to ra từ tâm
        cx = (x1 + x2) / 2
        cy = (y1 + y2) / 2
        
        w = (450.0 - 400.0) * scale_factor
        h = (250.0 - 200.0) * scale_factor
        
        new_x1 = cx - w/2
        new_y1 = cy - h/2
        new_x2 = cx + w/2
        new_y2 = cy + h/2
        
        # Format dữ liệu chuẩn Data Contract
        frame = {
            "frame_metadata": {
                "frame_id": i + 1,
                "timestamp": current_time + (i * dt)
            },
            "scene_understanding": {
                "weather": "rainy",
                "lighting": "night"
            },
            "objects": [
                {
                    "class_name": "car",
                    # Độ tự tin tăng dần khi xe ở gần (Camera nhìn rõ hơn)
                    "confidence": round(min(0.99, 0.75 + (0.24 * (i / num_frames))), 2),
                    "bbox": [round(new_x1, 1), round(new_y1, 1), round(new_x2, 1), round(new_y2, 1)],
                    "depth_z": round(current_depth, 2)
                }
            ],
            "lanes": {
                "left_lane": [[380.0, 720.0], [400.0, 600.0]],
                "right_lane": [[900.0, 720.0], [850.0, 600.0]]
            }
        }
        scenario_data.append(frame)
        
    return scenario_data

def main():
    output_dir = os.path.join(os.path.dirname(__file__), '../../data/mock')
    os.makedirs(output_dir, exist_ok=True)
    
    output_file = os.path.join(output_dir, 'L1_out_scenario_approaching_car.json')
    
    # Kịch bản tiêu chuẩn ngành (Euro NCAP / ADAS): Mô phỏng 5 giây (150 frames ở 30 fps)
    # Xe bắt đầu ở khoảng cách 60 mét, tiếp cận với tốc độ 10m/s (khoảng 36km/h)
    # Sau 5 giây, khoảng cách sẽ còn 10 mét (kích hoạt báo động)
    data = generate_approaching_car_scenario(num_frames=150, start_depth=60.0, fps=30)
    
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        
    print(f"✅ Đã tạo thành công dữ liệu mock (Kịch bản 5 giây) tại: {output_file}")
    print(f"✅ Tổng số frame mô phỏng: {len(data)}")

if __name__ == "__main__":
    main()
