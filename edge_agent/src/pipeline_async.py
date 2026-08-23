import cv2
import queue
import threading
import time
import numpy as np
from typing import Optional
import json
import struct
from src.Layer2.iou_tracker import IoUTracker
from src.Layer2.momentum_calculator import KalmanDepthVelocityFilter
from src.Layer2.cut_in_detector import CutInDetector
from src.layer4.templates import FALLBACK_WARNINGS

class RealtimePipeline:
    def __init__(self, model, max_fps: float = 30.0):
        self.model = model
        # Bounded queues with size 2 to keep latency extremely low
        self.raw_queue = queue.Queue(maxsize=2)
        self.result_queue = queue.Queue(maxsize=2)
        self.log_queue = queue.Queue(maxsize=100)
        self.is_running = False
        self.is_paused = False
        self.max_fps = max_fps
        self.cap = None

        self._producer_thread = None
        self._inference_thread = None
        
        self.tracker = IoUTracker()
        self.depth_filters = {}
        self.cutin_detector = CutInDetector(tlc_warning_seconds=2.0)



    def _producer_loop(self, source: str):
        self.cap = cv2.VideoCapture(source)
        if not self.cap.isOpened():
            print(f"Failed to open video source: {source}")
            self.is_running = False
            return

        fps_delay = 1.0 / self.max_fps

        while self.is_running and self.cap.isOpened():
            if self.is_paused:
                time.sleep(0.1)
                continue

            start_time = time.time()
            ret, frame = self.cap.read()
            if not ret:
                break

            # Drop-frame technique: if queue is full, remove oldest frame
            if self.raw_queue.full():
                try:
                    self.raw_queue.get_nowait()
                except queue.Empty:
                    pass
            
            self.raw_queue.put(frame)

            # Throttle reading to max_fps
            elapsed = time.time() - start_time
            sleep_time = fps_delay - elapsed
            if sleep_time > 0:
                time.sleep(sleep_time)

        self.cap.release()

    def _inference_loop(self):
        frame_id = 0
        while self.is_running:
            try:
                frame = self.raw_queue.get(timeout=1.0)
            except queue.Empty:
                if not self.cap or not self.cap.isOpened():
                    break
                continue

            inf_start = time.time()
            output, da_mask, ll_mask = self.model.predict(frame, frame_id=frame_id, return_masks=True)
            inf_time = (time.time() - inf_start) * 1000
            
            # Serialize metadata
            detections = [{"bbox": obj.bbox, "class_name": obj.class_name, "confidence": obj.confidence, "depth_z": obj.depth_z} for obj in output.objects]
            associated_objects = self.tracker.update(detections)
            
            timestamp = frame_id / self.max_fps
            objects_out = []
            
            has_lanes = False
            geometry = None
            if output.lanes and output.lanes.left_lane and len(output.lanes.left_lane) >= 2 and output.lanes.right_lane and len(output.lanes.right_lane) >= 2:
                has_lanes = True
                try:
                    geometry = self.cutin_detector.prepare_lane_geometry(output.lanes.left_lane, output.lanes.right_lane)
                except Exception:
                    has_lanes = False
            
            for assoc_obj in associated_objects:
                track_id = assoc_obj.track_id
                depth_z = assoc_obj.depth_z
                
                is_cut_in = False
                if has_lanes and geometry:
                    try:
                        assignment = self.cutin_detector.update_prepared(track_id, assoc_obj.bbox, timestamp, geometry)
                        is_cut_in = assignment.is_cut_in
                    except Exception:
                        pass
                
                if track_id not in self.depth_filters:
                    self.depth_filters[track_id] = KalmanDepthVelocityFilter(depth_z, timestamp)
                    ttc = 999.0
                    priority = "LOW"
                else:
                    est = self.depth_filters[track_id].update(depth_z, timestamp)
                    ttc = 999.0
                    
                    # Tinh chỉnh: Tránh TTC bị False Positive do nhiễu depth
                    # Yêu cầu vận tốc tiếp cận (closing speed) tối thiểu 1.5 m/s (~5.4 km/h) mới tính toán TTC
                    if est.relative_velocity_z < -1.5:
                        ttc = est.filtered_depth_z / abs(est.relative_velocity_z)
                        
                        # Nếu khoảng cách trên 30m, TTC thường không chính xác do monocular depth, bỏ qua
                        if est.filtered_depth_z > 30.0:
                            ttc = 999.0
                    
                    priority = "LOW"
                    if ttc <= 1.0:
                        priority = "EMERGENCY"
                    elif ttc <= 2.5 or is_cut_in:
                        priority = "HIGH"
                
                objects_out.append({
                    "track_id": track_id,
                    "bbox": assoc_obj.bbox,
                    "label": assoc_obj.class_name,
                    "prob": assoc_obj.confidence,
                    "z_distance": assoc_obj.depth_z,
                    "ttc": round(ttc, 2) if ttc < 999.0 else None,
                    "priority": priority,
                    "is_cut_in": is_cut_in,
                    "extra_info": assoc_obj.extra_info
                })

            # ====================================================
            # Layer 3: Decision Matrix (rule-based, synchronous)
            # ====================================================
            min_ttc = 999.0
            has_cut_in_global = False
            for obj in objects_out:
                obj_ttc = obj.get("ttc")
                if obj_ttc is not None and obj_ttc < min_ttc:
                    min_ttc = obj_ttc
                if obj.get("is_cut_in"):
                    has_cut_in_global = True

            active_event = "none"
            l3_priority = 3  # Normal
            audio_signal = "none"
            visual_signal = "none"
            mute_slm = False

            if min_ttc <= 1.0:
                active_event = "FCW"
                l3_priority = 1
                audio_signal = "urgent_beep"
                visual_signal = "red_overlay"
                mute_slm = True
            elif min_ttc <= 2.5:
                active_event = "FCW"
                l3_priority = 2
                audio_signal = "chime"
                visual_signal = "yellow_overlay"
            elif has_cut_in_global:
                active_event = "Cut-in"
                l3_priority = 2
                audio_signal = "chime"
                visual_signal = "yellow_overlay"

            # ====================================================
            # Layer 4: SLM Warning (fallback, synchronous)
            # ====================================================
            slm_warning = None
            fallback_warning = None
            if active_event != "none":
                fallback_warning = FALLBACK_WARNINGS.get(active_event)
                if not mute_slm:
                    # In production: call real SLM here
                    # For now: use fallback as SLM output
                    slm_warning = fallback_warning

            layer4_data = {
                "active_event": active_event,
                "priority_level": l3_priority,
                "audio_signal": audio_signal,
                "visual_signal": visual_signal,
                "mute_slm": mute_slm,
                "slm_warning": slm_warning,
                "fallback_warning": fallback_warning,
            }

            metadata = {
                "frame_id": frame_id,
                "inf_time_ms": round(inf_time),
                "objects": objects_out,
                "drivable_area": True if da_mask is not None else False,
                "lane_lines": True if ll_mask is not None else False,
                "layer4": layer4_data,
            }
            
            json_bytes = json.dumps(metadata).encode('utf-8')
            length_bytes = struct.pack('<I', len(json_bytes))

            frame_id += 1

            # DO NOT render bounding boxes on backend anymore.
            # ONLY blend segmentation masks
            if da_mask is not None and ll_mask is not None:
                color_area = np.zeros((frame.shape[0], frame.shape[1], 3), dtype=np.uint8)
                color_area[da_mask == 1] = [0, 255, 0]   # Drivable area = Green
                color_area[ll_mask == 1] = [0, 0, 255]   # Lane line = Red
                color_mask = np.mean(color_area, 2)
                frame[color_mask != 0] = frame[color_mask != 0] * 0.5 + color_area[color_mask != 0] * 0.5
                frame = frame.astype(np.uint8)

            ret, buffer = cv2.imencode('.jpg', frame)
            if ret:
                jpg_bytes = buffer.tobytes()
                
                # Multiplexed payload
                payload = length_bytes + json_bytes + jpg_bytes

                if self.result_queue.full():
                    try:
                        self.result_queue.get_nowait()
                    except queue.Empty:
                        pass
                
                self.result_queue.put(payload)

    def toggle_pause(self):
        self.is_paused = not self.is_paused
        return self.is_paused

    def start(self, source: str):
        self.stop() # Ensure previous run is stopped
        self.is_running = True

        # Clear queues
        while not self.raw_queue.empty(): self.raw_queue.get()
        while not self.result_queue.empty(): self.result_queue.get()
        while not self.log_queue.empty(): self.log_queue.get()
        
        self.tracker.reset()
        self.depth_filters.clear()
        self.cutin_detector.reset()

        self._producer_thread = threading.Thread(target=self._producer_loop, args=(source,), daemon=True)
        self._inference_thread = threading.Thread(target=self._inference_loop, daemon=True)

        self._producer_thread.start()
        self._inference_thread.start()

    def stop(self):
        self.is_running = False
        if self._producer_thread and self._producer_thread.is_alive():
            self._producer_thread.join(timeout=2.0)
        if self._inference_thread and self._inference_thread.is_alive():
            self._inference_thread.join(timeout=2.0)
        
        if self.cap:
            self.cap.release()

    def get_jpeg_frame(self, timeout=2.0) -> Optional[bytes]:
        try:
            return self.result_queue.get(timeout=timeout)
        except queue.Empty:
            return None

    def get_log(self, timeout=0.1) -> Optional[str]:
        try:
            return self.log_queue.get(timeout=timeout)
        except queue.Empty:
            return None
