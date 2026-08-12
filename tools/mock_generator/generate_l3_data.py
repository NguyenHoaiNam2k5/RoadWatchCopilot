"""
RoadWatch Copilot - Mock Data Generator (Tầng 3)

Sinh dữ liệu giả (Mock Data) Đầu ra Tầng 3 (Priority & Decision Matrix).
Tầng 3 nhận dữ liệu từ Tầng 2, áp dụng Rule-based để:
1. Xếp hạng mức độ ưu tiên (Arbitration) nếu có nhiều cảnh báo trùng lúc.
2. Quyết định tín hiệu phần cứng (Loa, Màn hình).
3. Ra quyết định MUTE (khóa mõm) Tầng 4 (SLM) nếu tình huống quá khẩn cấp.
"""

import os
import json
import time

def generate_l3_decision_scenario(num_frames=150, fps=30):
    scenario_data = []
    
    current_time = time.time()
    
    for i in range(num_frames):
        dt = 1.0 / fps
        timestamp = current_time + (i * dt)
        
        # Mô phỏng dựa trên Kịch bản 5 giây (150 frames)
        # - Frame 0 đến 75 (2.5 giây đầu): An toàn
        # - Frame 76 đến 120 (1.5 giây tiếp): Cảnh báo vàng (Warning)
        # - Frame 121 đến 150 (1 giây cuối): Cảnh báo đỏ (Critical - BEEP)
        
        active_event = "none"
        priority_level = 3
        audio_actuator = "none"
        visual_actuator = "none"
        mute_slm = False
        
        if i > 120:
            active_event = "FCW"
            priority_level = 1
            audio_actuator = "urgent_beep"
            visual_actuator = "red_overlay"
            mute_slm = True  # Tình huống sinh tử, CẤM SLM nói nhảm
        elif i > 75:
            active_event = "FCW"
            priority_level = 2
            audio_actuator = "none" # Chỉ cảnh báo hình ảnh, không kêu
            visual_actuator = "yellow_overlay"
            mute_slm = False # SLM ĐƯỢC PHÉP NÓI: "Chú ý xe phía trước"
            
        frame = {
            "frame_metadata": {
                "frame_id": i + 1,
                "timestamp": timestamp
            },
            "decision_matrix": {
                "active_event": active_event,
                "priority_level": priority_level, # 1: Sinh tử, 2: Chú ý, 3: Bình thường
                "actuation_signals": {
                    "audio": audio_actuator,
                    "visual": visual_actuator,
                    "mute_slm": mute_slm
                }
            },
            # Passthrough context là dữ liệu của Tầng 2 chuyển tiếp để Tầng 4 dùng
            "passthrough_context": {
                "scene_understanding": {"weather": "rainy", "lighting": "night"},
                "ttc_closest": 0.9 if i > 120 else (2.0 if i > 75 else 5.0)
            }
        }
        scenario_data.append(frame)
        
    return scenario_data

def main():
    output_dir = os.path.join(os.path.dirname(__file__), '../../data/mock')
    os.makedirs(output_dir, exist_ok=True)
    
    output_file = os.path.join(output_dir, 'L3_out_scenario_decision.json')
    
    data = generate_l3_decision_scenario(num_frames=150, fps=30)
    
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        
    print(f"✅ Đã tạo thành công dữ liệu mock Tầng 3 (Quyết định phần cứng) tại: {output_file}")
    print(f"✅ Tổng số frame mô phỏng: {len(data)}")

if __name__ == "__main__":
    main()
