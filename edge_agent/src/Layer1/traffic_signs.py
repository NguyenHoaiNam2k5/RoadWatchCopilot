import time
import json
import ast
import logging
from pathlib import Path
from typing import Any, List, Dict, Tuple, Optional
import cv2
import numpy as np

LOGGER = logging.getLogger(__name__)

def _parse_model_names(value: Optional[str]) -> Dict[int, str]:
    """Parse Ultralytics ONNX names metadata (Python repr or JSON)."""
    if not value:
        return {}
    parsed: Any
    try:
        parsed = json.loads(value)
    except json.JSONDecodeError:
        try:
            parsed = ast.literal_eval(value)
        except (SyntaxError, ValueError):
            return {}
    if isinstance(parsed, list):
        return {index: str(label) for index, label in enumerate(parsed)}
    if isinstance(parsed, dict):
        try:
            return {int(key): str(label) for key, label in parsed.items()}
        except (TypeError, ValueError):
            return {}
    return {}

import re
_SPEED_RE = re.compile(r"^Speed limit (\d+)km/h$", re.IGNORECASE)
_NUMERIC_SPEEDS = {"10", "20", "30", "40", "50", "60", "70", "80", "90", "100", "110", "120"}

def speed_value(label: str) -> Optional[int]:
    match = _SPEED_RE.match(label)
    if match:
        return int(match.group(1))
    return int(label) if label in _NUMERIC_SPEEDS else None

class TrafficSignEnsemble:
    """
    Tích hợp mô hình nhận diện biển báo và đọc số tốc độ (ONNX).
    Dựa trên logic từ roadwatch/perception.py nhưng tối ưu cho edge_agent.
    """
    def __init__(self, detector_onnx_path: str, classifier_onnx_path: str, confidence: float = 0.5):
        self.detector_path = Path(detector_onnx_path)
        self.classifier_path = Path(classifier_onnx_path)
        self.confidence = confidence
        self.image_size = 640
        self.detector_session = None
        self.classifier_session = None
        self.detector_names = {}
        self.classifier_names = {}
        self.error = None
        self.load()

    def load(self):
        if self.detector_session is not None:
            return
            
        try:
            import onnxruntime as ort
            available = ort.get_available_providers()
            # Try to use CUDA if available, fallback to CPU
            providers = ["CUDAExecutionProvider", "CPUExecutionProvider"] if "CUDAExecutionProvider" in available else ["CPUExecutionProvider"]
            
            # Load Detector
            if self.detector_path.exists():
                self.detector_session = ort.InferenceSession(str(self.detector_path), providers=providers)
                meta = self.detector_session.get_modelmeta().custom_metadata_map
                self.detector_names = _parse_model_names(meta.get("names"))
            
            # Load Classifier
            if self.classifier_path.exists():
                self.classifier_session = ort.InferenceSession(str(self.classifier_path), providers=providers)
                meta = self.classifier_session.get_modelmeta().custom_metadata_map
                self.classifier_names = _parse_model_names(meta.get("names"))
                
        except ImportError:
            self.error = "onnxruntime is not installed."
            LOGGER.warning(self.error)
        except Exception as exc:
            self.error = str(exc)
            LOGGER.exception("Error loading traffic sign ONNX models.")

    def _infer_detector(self, frame: np.ndarray) -> List[Dict[str, Any]]:
        if not self.detector_session:
            return []
            
        height, width = frame.shape[:2]
        scale = min(self.image_size / width, self.image_size / height)
        resized_w, resized_h = int(round(width * scale)), int(round(height * scale))
        resized = cv2.resize(frame, (resized_w, resized_h), interpolation=cv2.INTER_LINEAR)
        pad_x = (self.image_size - resized_w) // 2
        pad_y = (self.image_size - resized_h) // 2
        canvas = np.full((self.image_size, self.image_size, 3), 114, dtype=np.uint8)
        canvas[pad_y:pad_y + resized_h, pad_x:pad_x + resized_w] = resized
        rgb = cv2.cvtColor(canvas, cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0
        tensor = np.transpose(rgb, (2, 0, 1))[None]
        
        raw = self.detector_session.run(None, {self.detector_session.get_inputs()[0].name: tensor})[0]
        predictions = raw[0]
        if predictions.shape[0] < predictions.shape[1]:
            predictions = predictions.T
            
        class_scores = predictions[:, 4:]
        class_ids = np.argmax(class_scores, axis=1)
        confidences = class_scores[np.arange(len(class_ids)), class_ids]
        boxes_xywh = predictions[:, :4]
        
        keep = confidences >= self.confidence
        boxes_xywh = boxes_xywh[keep]
        confidences = confidences[keep]
        class_ids = class_ids[keep]
        
        nms_boxes = []
        for cx, cy, bw, bh in boxes_xywh:
            nms_boxes.append([float(cx - bw / 2), float(cy - bh / 2), float(bw), float(bh)])
            
        indices = cv2.dnn.NMSBoxes(nms_boxes, confidences.tolist(), self.confidence, 0.45)
        
        detections = []
        for index in np.asarray(indices).reshape(-1).tolist() if len(indices) else []:
            x, y, bw, bh = nms_boxes[index]
            x1 = max(0.0, (x - pad_x) / scale)
            y1 = max(0.0, (y - pad_y) / scale)
            x2 = min(float(width), (x + bw - pad_x) / scale)
            y2 = min(float(height), (y + bh - pad_y) / scale)
            class_id = int(class_ids[index])
            label = self.detector_names.get(class_id, str(class_id))
            
            detections.append({
                "bbox": [x1, y1, x2, y2],
                "confidence": float(confidences[index]),
                "class_id": class_id,
                "label": label,
            })
        return detections

    def _infer_classifier(self, crop: np.ndarray) -> Tuple[Optional[int], float]:
        if not self.classifier_session or not crop.size:
            return None, 0.0
            
        # Classifier input usually 160x160 or 224x224, wait ultralytics default is typically what was exported
        # For ultralytics classifier, standard preprocessing is needed:
        # Resize, center crop? Actually YOLO classification uses letterbox typically, but let's just resize
        # 160x160 is mentioned in roadwatch/perception.py
        resized = cv2.resize(crop, (160, 160))
        rgb = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0
        tensor = np.transpose(rgb, (2, 0, 1))[None]
        
        raw = self.classifier_session.run(None, {self.classifier_session.get_inputs()[0].name: tensor})[0]
        # output is [1, num_classes]
        scores = raw[0]
        class_id = int(np.argmax(scores))
        conf = float(scores[class_id])
        label = self.classifier_names.get(class_id, str(class_id))
        
        s_val = speed_value(label)
        if s_val is not None and conf >= 0.95: # Confidence gate 0.95 from roadwatch config
            return s_val, conf
        return None, conf

    def infer(self, frame: np.ndarray) -> List[Dict[str, Any]]:
        """
        Trả về danh sách các biển báo tốc độ tìm thấy trên frame.
        """
        if self.detector_session is None:
            return []
            
        detections = self._infer_detector(frame)
        height, width = frame.shape[:2]
        
        results = []
        for det in detections:
            # Chỉ quan tâm nếu là biển báo tốc độ hoặc có dạng chung chung
            label = det["label"]
            
            x1, y1, x2, y2 = det["bbox"]
            pad_x = max(2, int((x2 - x1) * 0.12))
            pad_y = max(2, int((y2 - y1) * 0.12))
            crop = frame[
                max(0, int(y1) - pad_y) : min(height, int(y2) + pad_y),
                max(0, int(x1) - pad_x) : min(width, int(x2) + pad_x),
            ]
            
            s_val, s_conf = self._infer_classifier(crop)
            if s_val is not None:
                det["speed_value"] = s_val
                det["speed_confidence"] = s_conf
                results.append(det)
                
        return results

class TrafficSignYOLO:
    """
    Tích hợp mô hình nhận diện biển báo YOLO (End-to-End).
    """
    def __init__(self, model_path: str, confidence: float = 0.5):
        self.model_path = Path(model_path)
        self.confidence = confidence
        self.model = None
        self.error = None
        self.load()

    def load(self):
        try:
            from ultralytics import YOLO
            if self.model_path.exists():
                self.model = YOLO(str(self.model_path))
            else:
                self.error = f"Model file not found: {self.model_path}"
                LOGGER.warning(self.error)
        except ImportError:
            self.error = "ultralytics is not installed."
            LOGGER.warning(self.error)
        except Exception as exc:
            self.error = str(exc)
            LOGGER.exception("Error loading YOLO model.")

    def infer(self, frame: np.ndarray) -> List[Dict[str, Any]]:
        if self.model is None:
            return []
            
        results = self.model(frame, verbose=False, conf=self.confidence)
        
        detections = []
        if len(results) > 0:
            result = results[0]
            boxes = result.boxes
            for i in range(len(boxes)):
                box = boxes[i]
                conf = float(box.conf[0])
                class_id = int(box.cls[0])
                label = result.names[class_id]
                x1, y1, x2, y2 = box.xyxy[0].tolist()
                
                det = {
                    "bbox": [x1, y1, x2, y2],
                    "confidence": conf,
                    "class_id": class_id,
                    "label": label,
                }
                
                s_val = speed_value(label)
                if s_val is not None:
                    det["speed_value"] = s_val
                    det["speed_confidence"] = conf
                    
                detections.append(det)
                
        return detections
