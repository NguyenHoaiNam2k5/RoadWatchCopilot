import argparse
import time
import json
from pathlib import Path
import cv2
import torch
import numpy as np

# Pydantic is widely available in Kaggle
from pydantic import BaseModel, Field
from typing import List, Literal

# Import YOLOPv2 utilities (must run within YOLOPv2 folder)
import sys
import os

# Pydantic Models (Copied from contracts.py to make script standalone)
class FrameMetadata(BaseModel):
    frame_id: int
    timestamp: float

class SceneUnderstanding(BaseModel):
    weather: Literal["clear", "rainy", "foggy"]
    lighting: Literal["day", "night", "twilight"]

class Lanes(BaseModel):
    left_lane: List[List[float]]
    right_lane: List[List[float]]

class RawObjectDetection(BaseModel):
    class_name: str
    confidence: float = Field(ge=0.0, le=1.0)
    bbox: List[float]  # [x1, y1, x2, y2]
    depth_z: float = Field(ge=0.0)

class Layer1_PerceptionOutput(BaseModel):
    frame_metadata: FrameMetadata
    scene_understanding: SceneUnderstanding
    objects: List[RawObjectDetection]
    lanes: Lanes

# Ensure YOLOPv2 utils are accessible
sys.path.append(os.getcwd())
try:
    from utils.utils import \
        time_synchronized, select_device, increment_path, \
        scale_coords, xyxy2xywh, non_max_suppression, split_for_trace_model, \
        driving_area_mask, lane_line_mask, LoadImages, plot_one_box, show_seg_result
except ImportError:
    print("Error: utils not found. Please ensure you are running this script from inside the YOLOPv2 directory.")
    sys.exit(1)

def extract_lanes_from_mask(mask: np.ndarray, sample_step=20) -> Lanes:
    """
    Extracts left and right lane coordinates from a binary lane mask.
    Splits the image in half horizontally.
    """
    h, w = mask.shape
    mid = w // 2
    
    left_mask = mask[:, :mid]
    right_mask = mask[:, mid:]
    
    left_y, left_x = np.where(left_mask > 0)
    right_y, right_x = np.where(right_mask > 0)
    
    right_x = right_x + mid # Shift back to original coordinates
    
    # Simple sampling to reduce data size
    left_lane_pts = []
    if len(left_y) > 0:
        # Group by y and take average x for that row, then sample
        unique_y = np.unique(left_y)
        for y in unique_y[::sample_step]:
            xs = left_x[left_y == y]
            x_avg = float(np.mean(xs))
            left_lane_pts.append([x_avg, float(y)])
            
    right_lane_pts = []
    if len(right_y) > 0:
        unique_y = np.unique(right_y)
        for y in unique_y[::sample_step]:
            xs = right_x[right_y == y]
            x_avg = float(np.mean(xs))
            right_lane_pts.append([x_avg, float(y)])
            
    return Lanes(left_lane=left_lane_pts, right_lane=right_lane_pts)

def estimate_depth_pinhole(y_max: float, img_h: int = 720, cam_h: float = 1.5, vfov_deg: float = 60.0) -> float:
    """
    Ước lượng chiều sâu dựa trên Pinhole Camera Model.
    Giả định: camera đặt song song với mặt đường (pitch = 0).
    - y_max: Tọa độ y dưới cùng của bounding box (điểm chạm đất).
    - img_h: Chiều cao ảnh thực tế (pixels).
    - cam_h: Chiều cao camera so với mặt đất (mét).
    - vfov_deg: Góc nhìn dọc (Vertical FOV) của camera (độ).
    """
    c_y = img_h / 2.0
    
    # Nếu điểm chạm đất nằm ở nửa trên bức ảnh (trên đường chân trời)
    # thì coi như vật thể ở rất xa, gán tạm 100m.
    if y_max <= c_y:
        return 100.0
        
    # Tính tiêu cự dọc f_y (đơn vị: pixels)
    vfov_rad = np.deg2rad(vfov_deg)
    f_y = c_y / np.tan(vfov_rad / 2.0)
    
    # Công thức tam giác đồng dạng (Inverse Perspective)
    depth_z = (cam_h * f_y) / (y_max - c_y)
    
    return float(depth_z)

def make_parser():
    parser = argparse.ArgumentParser()
    parser.add_argument('--weights', type=str, default='data/weights/yolopv2.pt', help='model.pt path(s)')
    parser.add_argument('--source', type=str, default='data/1.mp4', help='source file/folder')
    parser.add_argument('--img-size', type=int, default=640, help='inference size (pixels)')
    parser.add_argument('--conf-thres', type=float, default=0.3, help='object confidence threshold')
    parser.add_argument('--iou-thres', type=float, default=0.45, help='IOU threshold for NMS')
    parser.add_argument('--device', default='0', help='cuda device, i.e. 0 or cpu')
    parser.add_argument('--output-jsonl', type=str, default='layer1_output.jsonl', help='Path to output jsonl file')
    return parser

def detect(opt):
    source, weights, imgsz = opt.source, opt.weights, opt.img_size
    device = select_device(opt.device)
    half = device.type != 'cpu'

    # Load model
    print(f"Loading model from {weights}...")
    model = torch.jit.load(weights)
    model = model.to(device)
    if half:
        model.half()
    model.eval()

    # Dataloader
    stride = 32
    dataset = LoadImages(source, img_size=imgsz, stride=stride)

    if device.type != 'cpu':
        model(torch.zeros(1, 3, imgsz, imgsz).to(device).type_as(next(model.parameters())))

    out_file = open(opt.output_jsonl, 'w', encoding='utf-8')
    print(f"Starting inference. Output will be saved to {opt.output_jsonl}")

    frame_idx = 0
    start_time = time.time()
    
    vid_path, vid_writer = None, None
    
    # Class names for YOLOPv2 (usually just 'car' or standard COCO, here we map to 'car')
    # Since YOLOPv2 object detection focuses on vehicles
    names = ['car'] 
    
    for path, img, im0s, vid_cap in dataset:
        img = torch.from_numpy(img).to(device)
        img = img.half() if half else img.float()
        img /= 255.0

        if img.ndimension() == 3:
            img = img.unsqueeze(0)

        # Inference
        [pred, anchor_grid], seg, ll = model(img)
        pred = split_for_trace_model(pred, anchor_grid)
        pred = non_max_suppression(pred, opt.conf_thres, opt.iou_thres, classes=None, agnostic=False)

        # lane_line_mask usually returns (H, W) or (B, H, W)
        ll_seg_mask = lane_line_mask(ll) 
        
        # Ensure it's a numpy 2D array
        if isinstance(ll_seg_mask, torch.Tensor):
            ll_seg_mask_np = ll_seg_mask.squeeze().cpu().numpy()
        else:
            ll_seg_mask_np = ll_seg_mask
            
        if len(ll_seg_mask_np.shape) == 3: # (B, H, W)
            ll_seg_mask_np = ll_seg_mask_np[0]

        # Process detections for the first image in batch
        det = pred[0]
        
        objects_list = []
        if len(det):
            # Rescale boxes from img_size to im0 size
            det[:, :4] = scale_coords(img.shape[2:], det[:, :4], im0s.shape).round()
            
            for *xyxy, conf, cls in reversed(det):
                cls_id = int(cls)
                class_name = names[cls_id] if cls_id < len(names) else str(cls_id)
                x1, y1, x2, y2 = [float(c) for c in xyxy]
                # Tính depth_z bằng hàm toán học Pinhole (không cần model nặng)
                # im0s là frame ảnh gốc có shape (H, W, C)
                img_height = im0s.shape[0] if len(im0s.shape) > 1 else 720
                depth_est = estimate_depth_pinhole(y2, img_h=img_height, cam_h=1.5)
                
                # Create RawObjectDetection object
                obj = RawObjectDetection(
                    class_name=class_name,
                    confidence=float(conf),
                    bbox=[x1, y1, x2, y2],
                    depth_z=depth_est
                )
                objects_list.append(obj)
        
        # Process Lanes
        # Note: We pass original image height/width scale if necessary, but here we process the mask directly.
        # The mask returned by lane_line_mask might be in original resolution or resized. 
        # Typically it's in original resolution for YOLOP demo utils.
        lanes = extract_lanes_from_mask(ll_seg_mask_np, sample_step=20)
        
        # Build Layer 1 Output Pydantic Model
        output_data = Layer1_PerceptionOutput(
            frame_metadata=FrameMetadata(
                frame_id=frame_idx,
                timestamp=time.time() - start_time # Relative timestamp
            ),
            scene_understanding=SceneUnderstanding(
                weather="clear",  # Hardcoded
                lighting="day"    # Hardcoded
            ),
            objects=objects_list,
            lanes=lanes
        )
        
        # Serialize to JSON and write to jsonl
        out_file.write(output_data.model_dump_json() + '\n')
        
        if frame_idx % 30 == 0:
            print(f"Processed frame {frame_idx}...")
            
        frame_idx += 1

        # Visual output rendering
        da_seg_mask = driving_area_mask(seg)
        show_seg_result(im0s, (da_seg_mask, ll_seg_mask), is_demo=True)
        for obj in objects_list:
            plot_one_box(obj.bbox, im0s, label=f"{obj.class_name} {obj.confidence:.2f} d:{obj.depth_z:.1f}m", line_thickness=3)
            
        save_path = str(Path(opt.output_jsonl).with_suffix('.mp4'))
        if vid_path != save_path:  # new video
            vid_path = save_path
            if isinstance(vid_writer, cv2.VideoWriter):
                vid_writer.release()
            if vid_cap:  
                fps = vid_cap.get(cv2.CAP_PROP_FPS)
                w, h = im0s.shape[1], im0s.shape[0]
            else:  
                fps, w, h = 30, im0s.shape[1], im0s.shape[0]
            vid_writer = cv2.VideoWriter(save_path, cv2.VideoWriter_fourcc(*'mp4v'), fps, (w, h))
        vid_writer.write(im0s)

    out_file.close()
    if isinstance(vid_writer, cv2.VideoWriter):
        vid_writer.release()
    print(f"Finished processing {frame_idx} frames. Output saved to {opt.output_jsonl} and {save_path}")


if __name__ == '__main__':
    opt = make_parser().parse_args()
    print(opt)
    with torch.no_grad():
        detect(opt)
