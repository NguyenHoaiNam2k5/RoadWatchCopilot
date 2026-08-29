import os
import sys
import time
import numpy as np
import torch
from typing import Optional, List
from typing import Optional, List

# Include Layer 1 contracts
from ..contracts import (
    Layer1_PerceptionOutput, 
    FrameMetadata, 
    SceneUnderstanding, 
    Lanes, 
    RawObjectDetection
)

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
    """
    c_y = img_h / 2.0
    
    # Nếu điểm chạm đất nằm ở nửa trên bức ảnh (trên đường chân trời)
    if y_max <= c_y:
        return 100.0
        
    vfov_rad = np.deg2rad(vfov_deg)
    f_y = c_y / np.tan(vfov_rad / 2.0)
    
    depth_z = (cam_h * f_y) / (y_max - c_y)
    return float(depth_z)


class PerceptionModel:
    def __init__(self, weights_path: str, device: Optional[str] = None, yolopv2_dir: Optional[str] = None):
        """
        Khởi tạo mô hình YOLOPv2.
        yolopv2_dir là đường dẫn tới thư mục git repo của YOLOPv2 để import utils.
        """
        if device is None:
            device = 'cuda' if torch.cuda.is_available() else 'cpu'
        self.device = torch.device(device)
        self.half = self.device.type != 'cpu'
        self.img_size = 640
        self.conf_thres = 0.3
        self.iou_thres = 0.45
        
        # Thêm thư viện YOLOPv2 vào path để import utils
        if yolopv2_dir:
            sys.path.append(os.path.abspath(yolopv2_dir))
            
        # Thử import utils (để kiểm tra lỗi sớm)
        try:
            from utils.utils import (
                select_device, scale_coords, non_max_suppression, 
                split_for_trace_model, lane_line_mask, driving_area_mask
            )
            self.scale_coords = scale_coords
            self.non_max_suppression = non_max_suppression
            self.split_for_trace_model = split_for_trace_model
            self.lane_line_mask = lane_line_mask
            self.driving_area_mask = driving_area_mask
        except ImportError:
            raise ImportError(f"Không thể import YOLOPv2 utils. Đảm bảo YOLOPv2 repo tồn tại tại: {yolopv2_dir}")

        if not os.path.exists(weights_path):
            raise FileNotFoundError(f"Không tìm thấy file model (weights) tại: {weights_path}")
            
        print(f"Loading YOLOPv2 model from {weights_path} to {self.device}...")
        self.model = torch.jit.load(weights_path, map_location=self.device)
        if self.half:
            self.model.half()
        self.model.eval()
        print("Mô hình đã load thành công.")

        # Khởi tạo cụm mô hình đọc biển báo tốc độ
        self.traffic_signs_engine = None
        base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
        
        yolo_path = os.path.join(base_dir, "models", "yolo11s_vietnam_traffic.pt")
        detector_path = os.path.join(base_dir, "models", "roadwatch_detector_v2.onnx")
        classifier_path = os.path.join(base_dir, "models", "roadwatch_speed_digits_v2.onnx")
        
        if os.path.exists(yolo_path):
            try:
                from .traffic_signs import TrafficSignYOLO
                print(f"Loading Traffic Sign YOLO model from {yolo_path}...")
                self.traffic_signs_engine = TrafficSignYOLO(yolo_path)
                if self.traffic_signs_engine.error:
                    print(f"Lỗi khi load Traffic Sign YOLO: {self.traffic_signs_engine.error}")
                    self.traffic_signs_engine = None
                else:
                    print("Tích hợp Traffic Sign YOLO (End-to-End) thành công.")
            except Exception as e:
                print(f"Không thể khởi tạo Traffic Sign YOLO: {e}")
        elif os.path.exists(detector_path) and os.path.exists(classifier_path):
            try:
                from .traffic_signs import TrafficSignEnsemble
                print(f"Loading Traffic Sign ONNX models from {base_dir}/models...")
                self.traffic_signs_engine = TrafficSignEnsemble(detector_path, classifier_path)
                if self.traffic_signs_engine.error:
                    print(f"Lỗi khi load Traffic Sign Ensemble: {self.traffic_signs_engine.error}")
                    self.traffic_signs_engine = None
                else:
                    print("Tích hợp Traffic Sign Phase 2 thành công.")
            except Exception as e:
                print(f"Không thể khởi tạo Traffic Sign Ensemble: {e}")
        else:
            print("Không tìm thấy model biển báo ONNX hay YOLO. Chức năng đọc biển báo sẽ bị bỏ qua.")

    def predict(self, frame_np: np.ndarray, frame_id: int = 0, return_masks: bool = False):
        """
        Chạy Inference trên 1 frame ảnh numpy (H, W, C) định dạng BGR (như cv2.imread).
        """
        start_time = time.time()
        
        # Tiền xử lý ảnh (Resize, normalize, to tensor)
        # YOLOPv2 mong đợi input shape là (1, 3, 640, 640)
        import cv2
        from utils.utils import letterbox
        img, ratio, (dw, dh) = letterbox(frame_np, new_shape=self.img_size, auto=True)
        img = img[:, :, ::-1].transpose(2, 0, 1)  # BGR to RGB, to 3xHxW
        img = np.ascontiguousarray(img)
        
        img_tensor = torch.from_numpy(img).to(self.device)
        img_tensor = img_tensor.half() if self.half else img_tensor.float()
        img_tensor /= 255.0
        
        if img_tensor.ndimension() == 3:
            img_tensor = img_tensor.unsqueeze(0)

        # Inference
        with torch.no_grad():
            [pred, anchor_grid], seg, ll = self.model(img_tensor)
            
            # Xử lý Hậu kỳ (Post-processing)
            pred = self.split_for_trace_model(pred, anchor_grid)
            pred = self.non_max_suppression(pred, self.conf_thres, self.iou_thres, classes=None, agnostic=False)

            from utils.utils import driving_area_mask
            
            da_seg_mask = driving_area_mask(seg)
            if isinstance(da_seg_mask, torch.Tensor):
                da_seg_mask_np = da_seg_mask.squeeze().cpu().numpy()
            else:
                da_seg_mask_np = da_seg_mask
                
            if len(da_seg_mask_np.shape) == 3:
                da_seg_mask_np = da_seg_mask_np[0]

            ll_seg_mask = self.lane_line_mask(ll) 
            if isinstance(ll_seg_mask, torch.Tensor):
                ll_seg_mask_np = ll_seg_mask.squeeze().cpu().numpy()
            else:
                ll_seg_mask_np = ll_seg_mask
                
            if len(ll_seg_mask_np.shape) == 3:
                ll_seg_mask_np = ll_seg_mask_np[0]
                
        # YOLOPv2's lane_line_mask already removes the letterbox padding and outputs a 720x1280 mask
        # We just need to resize it directly back to the original image dimensions
        ll_seg_mask_np = cv2.resize(ll_seg_mask_np, (frame_np.shape[1], frame_np.shape[0]), interpolation=cv2.INTER_NEAREST)
        da_seg_mask_np = cv2.resize(da_seg_mask_np, (frame_np.shape[1], frame_np.shape[0]), interpolation=cv2.INTER_NEAREST)
                
        # Trích xuất Lanes
        lanes = extract_lanes_from_mask(ll_seg_mask_np, sample_step=20)
        
        # Trích xuất Objects
        det = pred[0]
        objects_list = []
        names = ['car'] 
        
        if len(det):
            # scale_coords nhận params: (shape_truoc, det, shape_sau)
            det[:, :4] = self.scale_coords(img_tensor.shape[2:], det[:, :4], frame_np.shape).round()
            
            for *xyxy, conf, cls in reversed(det):
                x1, y1, x2, y2 = xyxy
                cls_id = int(cls)
                class_name = names[cls_id] if cls_id < len(names) else str(cls_id)
                z_depth = estimate_depth_pinhole(y_max=y2)
                
                obj = RawObjectDetection(
                    class_name=class_name,
                    confidence=float(conf),
                    bbox=[float(x1), float(y1), float(x2), float(y2)],
                    depth_z=z_depth,
                    extra_info={"source": "yolopv2"}
                )
                objects_list.append(obj)

        # Chạy Traffic Sign Ensemble nếu có
        if getattr(self, 'traffic_signs_engine', None) is not None:
            try:
                sign_detections = self.traffic_signs_engine.infer(frame_np)
                for s_det in sign_detections:
                    sx1, sy1, sx2, sy2 = s_det["bbox"]
                    z_depth = estimate_depth_pinhole(y_max=sy2)
                    
                    obj = RawObjectDetection(
                        class_name="speed_sign",
                        confidence=s_det.get("speed_confidence", s_det["confidence"]),
                        bbox=[float(sx1), float(sy1), float(sx2), float(sy2)],
                        depth_z=z_depth,
                        extra_info={
                            "source": "roadwatch_sign_phase2",
                            "speed_value": s_det.get("speed_value"),
                            "detector_confidence": s_det["confidence"],
                            "detector_label": s_det["label"]
                        }
                    )
                    objects_list.append(obj)
            except Exception as e:
                import logging
                logging.getLogger(__name__).exception(f"Lỗi khi nhận diện biển báo: {e}")

        # Thông tin cảnh mặc định (Do YOLOPv2 ko có classification thời tiết)
        scene = SceneUnderstanding(weather="clear", lighting="day")
        
        output = Layer1_PerceptionOutput(
            frame_metadata=FrameMetadata(
                frame_id=frame_id,
                timestamp=time.time() - start_time
            ),
            scene_understanding=scene,
            objects=objects_list,
            lanes=lanes
        )
        if return_masks:
            return output, da_seg_mask_np, ll_seg_mask_np
        return output
