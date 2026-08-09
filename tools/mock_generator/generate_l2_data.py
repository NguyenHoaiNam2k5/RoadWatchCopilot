"""
RoadWatch Copilot - Mock Data Generator (Tầng 2)

Sinh dữ liệu giả (Mock Data) Đầu ra Tầng 2 theo kịch bản:
- Kịch bản tiêu chuẩn (5 giây): Xe phía trước tiến lại gần, vận tốc tương đối 10m/s.
- Output: Bao gồm Track ID, Tính toán TTC, Phân loại mức độ nguy hiểm, Cờ cảnh báo FCW.
"""

import os
import json
import time

def generate_l2_approaching_scenario(num_frames=150, start_depth=60.0, fps=30):
    scenario_data = []
    
    # Bounding box ban đầu (nhỏ, ở xa)
    x1, y1, x2, y2 = 400.0, 200.0, 450.0, 250.0
    
    current_depth = start_depth
    current_time = time.time()
    relative_speed = 10.0 # m/s
    track_id = 1
    
    for i in range(num_frames):
        dt = 1.0 / fps
        current_depth = current_depth - (relative_speed * dt)
        if current_depth < 0.1:
            current_depth = 0.1
            
        # Tính TTC (Time To Collision) và làm tròn 2 chữ số
        ttc = round(current_depth / relative_speed if relative_speed > 0 else 99.9, 2)
        
        # Phân loại mức độ nguy hiểm theo chuẩn ADAS
        if ttc <= 1.0:
            hazard_level = "critical"
            trigger_fcw = True
        elif ttc <= 2.5:
            hazard_level = "warning"
            trigger_fcw = False
        else:
            hazard_level = "safe"
            trigger_fcw = False
            
        # Bbox to dần lên tỷ lệ nghịch với khoảng cách
        scale_factor = 1.0 + (start_depth - current_depth) * 0.1
        cx = (x1 + x2) / 2
        cy = (y1 + y2) / 2
        w = (450.0 - 400.0) * scale_factor
        h = (250.0 - 200.0) * scale_factor
        
        new_x1 = cx - w/2
        new_y1 = cy - h/2
        new_x2 = cx + w/2
        new_y2 = cy + h/2
        
        frame = {
            "frame_metadata": {
                "frame_id": i + 1,
                "timestamp": current_time + (i * dt)
            },
            "scene_understanding": {
                "weather": "rainy",
                "lighting": "night"
            },
            "tracked_objects": [
                {
                    "track_id": track_id,
                    "class_name": "car",
                    "bbox": [round(new_x1, 1), round(new_y1, 1), round(new_x2, 1), round(new_y2, 1)],
                    "depth_z": round(current_depth, 2),
                    "kinematics": {
                        "relative_velocity_z": -relative_speed, # Tiến lại gần là số âm
                        "ttc": ttc,
                        "is_cut_in": False,
                        "hazard_level": hazard_level
                    }
                }
            ],
            "system_alerts": {
                "trigger_fcw": trigger_fcw,
                "trigger_ldw": False
            }
        }
        scenario_data.append(frame)
        
    return scenario_data

def main():
    output_dir = os.path.join(os.path.dirname(__file__), '../../data/mock')
    os.makedirs(output_dir, exist_ok=True)
    
    output_file = os.path.join(output_dir, 'L2_out_scenario_approaching_car.json')
    
    data = generate_l2_approaching_scenario(num_frames=150, start_depth=60.0, fps=30)
    
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        
    print(f"✅ Đã tạo thành công dữ liệu mock Tầng 2 (Kịch bản 5 giây) tại: {output_file}")
    print(f"✅ Tổng số frame mô phỏng: {len(data)}")

if __name__ == "__main__":
    main()
