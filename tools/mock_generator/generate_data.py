"""RoadWatch Copilot - Mock Data Generator cho L1 và Multi-Object Tracking."""

import os
import json
import time


MOT_TOTAL_FRAMES = 240
MOT_SECONDARY_ENTRY_FRAME = 21
MOT_SECONDARY_EXIT_FRAME = 99
MOT_LOW_CONFIDENCE_FRAMES = tuple(range(56, 63))
MOT_PRIMARY_MISSING_INTERVALS = ((101, 110), (131, 160), (181, 211))
MOT_PRIMARY_EXIT_FRAME = 229


def _bbox_from_center(center_x, center_y, width, height):
    """Tạo bbox [x1, y1, x2, y2] từ tâm và kích thước."""
    return [
        round(center_x - width / 2, 1),
        round(center_y - height / 2, 1),
        round(center_x + width / 2, 1),
        round(center_y + height / 2, 1),
    ]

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


def generate_multi_object_tracking_scenario(
    num_frames=MOT_TOTAL_FRAMES,
    fps=30,
    start_timestamp=None,
):
    """Sinh chuỗi detection khó để kiểm thử Multi-Object Tracking.

    Không đưa ID thật của hai xe vào payload L1 vì track ID phải do tracker suy ra.
    Xe chính đi từ trái sang phải, mất detection lần lượt 10, 30 và 31 frame,
    sau đó đi ra khỏi khung hình. Xe thứ hai đi vào từ bên phải, giao nhau với
    xe chính, bị giảm confidence trong 7 frame rồi đi ra bên trái.
    """
    current_time = time.time() if start_timestamp is None else start_timestamp
    dt = 1.0 / fps
    missing_primary_frames = {
        frame_id
        for start_frame, end_frame in MOT_PRIMARY_MISSING_INTERVALS
        for frame_id in range(start_frame, end_frame + 1)
    }
    low_confidences = (0.62, 0.42, 0.22, 0.12, 0.24, 0.45, 0.68)
    scenario_data = []

    for frame_id in range(1, num_frames + 1):
        objects = []

        # Xe chính: chuyển động đều sang phải và tiếp tục chuyển động cả khi
        # detector mất dấu. Tracker cần dự đoán vị trí để nối lại đúng track.
        if frame_id <= MOT_PRIMARY_EXIT_FRAME and frame_id not in missing_primary_frames:
            primary_depth = max(8.0, 60.0 - 0.17 * (frame_id - 1))
            primary_scale = 1.0 + (60.0 - primary_depth) * 0.008
            objects.append(
                {
                    "class_name": "car",
                    "confidence": round(min(0.98, 0.90 + 0.0003 * frame_id), 2),
                    "bbox": _bbox_from_center(
                        300.0 + 4.0 * (frame_id - 1),
                        300.0,
                        100.0 * primary_scale,
                        70.0 * primary_scale,
                    ),
                    "depth_z": round(primary_depth, 2),
                }
            )

        # Xe thứ hai: xuất hiện ở mép phải từ frame 21, cắt qua quỹ đạo xe
        # chính quanh frame 65 và rời mép trái sau frame 99.
        if MOT_SECONDARY_ENTRY_FRAME <= frame_id <= MOT_SECONDARY_EXIT_FRAME:
            confidence = 0.93
            if frame_id in MOT_LOW_CONFIDENCE_FRAMES:
                confidence = low_confidences[
                    frame_id - MOT_LOW_CONFIDENCE_FRAMES[0]
                ]
            secondary_depth = 42.0 - 0.10 * (
                frame_id - MOT_SECONDARY_ENTRY_FRAME
            )
            objects.append(
                {
                    "class_name": "car",
                    "confidence": confidence,
                    "bbox": _bbox_from_center(
                        1240.0
                        - 15.5 * (frame_id - MOT_SECONDARY_ENTRY_FRAME),
                        300.0,
                        106.0,
                        74.0,
                    ),
                    "depth_z": round(secondary_depth, 2),
                }
            )

        # Đảo thứ tự detection để tracker không thể dựa vào vị trí trong mảng.
        if frame_id % 2 == 0:
            objects.reverse()

        scenario_data.append(
            {
                "frame_metadata": {
                    "frame_id": frame_id,
                    "timestamp": current_time + ((frame_id - 1) * dt),
                },
                "scene_understanding": {
                    "weather": "rainy",
                    "lighting": "night",
                },
                "objects": objects,
                "lanes": {
                    "left_lane": [[380.0, 720.0], [400.0, 600.0]],
                    "right_lane": [[900.0, 720.0], [850.0, 600.0]],
                },
            }
        )

    return scenario_data

def main():
    output_dir = os.path.join(os.path.dirname(__file__), '../../data/mock')
    os.makedirs(output_dir, exist_ok=True)
    
    output_file = os.path.join(output_dir, 'L1_out_scenario_approaching_car.json')
    
    # Chuỗi 240 frame bao phủ các tình huống khó của Multi-Object Tracking:
    # hai xe, giao nhau, confidence thấp, mất dấu 10/30/31 frame và frame rỗng.
    data = generate_multi_object_tracking_scenario(
        num_frames=MOT_TOTAL_FRAMES,
        fps=30,
    )
    
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        
    print(f"✅ Đã tạo dữ liệu mock L1 Multi-Object Tracking tại: {output_file}")
    print(f"✅ Tổng số frame mô phỏng: {len(data)}")

if __name__ == "__main__":
    main()
