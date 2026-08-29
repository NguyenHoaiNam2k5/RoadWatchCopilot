"""
RoadWatch Copilot - System Data Contracts
Định nghĩa Hợp đồng dữ liệu (Giao thức giao tiếp) giữa 4 Tầng trong Pipeline.
Sử dụng Pydantic để Validate (xác thực) tính toàn vẹn của dữ liệu ở runtime.
"""

from pydantic import BaseModel, Field
from typing import List, Literal

# ==========================================
# CÁC MODEL DÙNG CHUNG (COMMON)
# ==========================================

class FrameMetadata(BaseModel):
    frame_id: int
    timestamp: float

class SceneUnderstanding(BaseModel):
    weather: Literal["clear", "rainy", "foggy"]
    lighting: Literal["day", "night", "twilight"]

class Lanes(BaseModel):
    left_lane: List[List[float]]
    right_lane: List[List[float]]


# ==========================================
# TẦNG 1: PERCEPTION OUTPUT (Nhận diện tĩnh)
# ==========================================

class RawObjectDetection(BaseModel):
    class_name: str
    confidence: float = Field(ge=0.0, le=1.0)
    bbox: List[float]  # [x1, y1, x2, y2]
    depth_z: float = Field(ge=0.0)
    extra_info: dict = Field(default_factory=dict) # To store things like speed_value, etc.

class Layer1_PerceptionOutput(BaseModel):
    """Đầu ra của Tầng 1 (YOLO + Depth + Lane) - Truyền xuống Tầng 2"""
    frame_metadata: FrameMetadata
    scene_understanding: SceneUnderstanding
    objects: List[RawObjectDetection]
    lanes: Lanes


# ==========================================
# TẦNG 2: KINEMATICS OUTPUT (Động học)
# ==========================================

class AssociatedObject(RawObjectDetection):
    """Detection đã có track_id, là kết quả Data Association ở đầu Tầng 2."""
    track_id: int = Field(ge=1)

class KinematicsState(BaseModel):
    relative_velocity_z: float # m/s (Âm = tiến lại gần)
    ttc: float = Field(ge=0.0) # Time to collision (giây)
    relative_acceleration_z: float = 0.0
    lateral_velocity_x: float = 0.0
    tlc: float = Field(default=99.9, ge=0.0)
    is_predictive_cut_in: bool = False
    is_cut_in: bool
    hazard_level: Literal["safe", "warning", "critical"]

class TrackedObject(BaseModel):
    track_id: int
    class_name: str
    bbox: List[float]
    depth_z: float
    kinematics: KinematicsState

class SystemAlertFlags(BaseModel):
    trigger_fcw: bool
    trigger_ldw: bool

class Layer2_KinematicsOutput(BaseModel):
    """Đầu ra của Tầng 2 (ByteTrack + TTC) - Truyền xuống Tầng 3"""
    frame_metadata: FrameMetadata
    scene_understanding: SceneUnderstanding
    tracked_objects: List[TrackedObject]
    system_alerts: SystemAlertFlags
    lanes: Lanes | None = None


# ==========================================
# TẦNG 3: DECISION MATRIX (Phản xạ & Mute)
# ==========================================

class ActuationSignals(BaseModel):
    audio: Literal["none", "chime", "urgent_beep"]
    visual: Literal["none", "yellow_overlay", "red_overlay"]
    mute_slm: bool

class DecisionMatrix(BaseModel):
    active_event: Literal["none", "FCW", "LDW", "Cut-in"]
    priority_level: int = Field(ge=1, le=3) # 1: Sinh tử, 2: Cảnh báo, 3: Bình thường
    actuation_signals: ActuationSignals

class PassthroughContext(BaseModel):
    scene_understanding: SceneUnderstanding
    ttc_closest: float
    tracked_objects: List[TrackedObject] = Field(default_factory=list)
    lanes: Lanes | None = None

class Layer3_DecisionOutput(BaseModel):
    """Đầu ra của Tầng 3 (Priority Matrix) - Truyền ra Loa/Màn hình và truyền xuống Tầng 4"""
    frame_metadata: FrameMetadata
    decision_matrix: DecisionMatrix
    passthrough_context: PassthroughContext
