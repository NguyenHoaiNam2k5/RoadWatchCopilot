import logging
from edge_agent.src.contracts import (
    Layer2_KinematicsOutput,
    Layer3_DecisionOutput,
    DecisionMatrix,
    ActuationSignals,
    PassthroughContext,
)

logger = logging.getLogger(__name__)

class PriorityDecisionMatrix:
    """
    Tầng 3: Priority & Decision Matrix (Rule-based)
    Phản xạ cứng dựa trên quy tắc, đánh giá TTC và phát tín hiệu khẩn cấp.
    """
    
    def __init__(self, fcw_ttc_threshold: float = 1.0, warning_ttc_threshold: float = 2.5):
        self.fcw_ttc_threshold = fcw_ttc_threshold
        self.warning_ttc_threshold = warning_ttc_threshold

    def process(self, layer2_data: Layer2_KinematicsOutput) -> Layer3_DecisionOutput:
        """
        Nhận kết quả từ Tầng 2, đánh giá mức độ khẩn cấp, xuất ra Tầng 3.
        """
        min_ttc = 999.0
        has_cut_in = False
        
        # Tìm rủi ro cao nhất từ các xe đang theo dõi
        for obj in layer2_data.tracked_objects:
            ttc = obj.kinematics.ttc
            if ttc > 0 and ttc < min_ttc:
                min_ttc = ttc
            
            if obj.kinematics.is_cut_in:
                has_cut_in = True

        # Quyết định dựa trên Rule-based
        active_event = "none"
        priority_level = 3  # Normal
        audio = "none"
        visual = "none"
        mute_slm = False
        
        if min_ttc <= self.fcw_ttc_threshold:
            # Sinh tử - FCW Khẩn cấp
            active_event = "FCW"
            priority_level = 1
            audio = "urgent_beep"
            visual = "red_overlay"
            mute_slm = True  # Chặn Tầng 4
            logger.warning(f"🚨 TẦNG 3 - FCW KÍCH HOẠT (TTC={min_ttc:.2f}s) - MUTE TẦNG 4!")
        elif min_ttc <= self.warning_ttc_threshold:
            # Cảnh báo sớm
            active_event = "FCW"
            priority_level = 2
            audio = "chime"
            visual = "yellow_overlay"
            mute_slm = False
        elif has_cut_in:
            # Cảnh báo Tạt đầu
            active_event = "Cut-in"
            priority_level = 2
            audio = "chime"
            visual = "yellow_overlay"
            mute_slm = False

        # Build Data Contract
        actuation_signals = ActuationSignals(
            audio=audio,
            visual=visual,
            mute_slm=mute_slm
        )
        
        decision_matrix = DecisionMatrix(
            active_event=active_event,
            priority_level=priority_level,
            actuation_signals=actuation_signals
        )
        
        passthrough_context = PassthroughContext(
            scene_understanding=layer2_data.scene_understanding,
            ttc_closest=min_ttc if min_ttc < 999.0 else -1.0,
            tracked_objects=layer2_data.tracked_objects,
            lanes=layer2_data.lanes
        )
        
        return Layer3_DecisionOutput(
            frame_metadata=layer2_data.frame_metadata,
            decision_matrix=decision_matrix,
            passthrough_context=passthrough_context
        )
