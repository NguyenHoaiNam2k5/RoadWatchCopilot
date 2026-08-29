import cv2
import json
import argparse
from pathlib import Path

def render_video(video_source: Path, log_file: Path, output_video: Path):
    if not video_source.exists():
        print(f"Error: Video source {video_source} not found.")
        return
    if not log_file.exists():
        print(f"Error: Log file {log_file} not found.")
        return

    # Read the log file and parse Layer3_DecisionOutput per frame
    logs = {}
    with log_file.open('r') as f:
        for line in f:
            if not line.strip():
                continue
            try:
                data = json.loads(line)
                frame_id = data.get("frame_metadata", {}).get("frame_id", -1)
                if frame_id >= 0:
                    logs[frame_id] = data
            except json.JSONDecodeError:
                pass

    cap = cv2.VideoCapture(str(video_source))
    if not cap.isOpened():
        print(f"Error: Could not open video {video_source}")
        return

    # Get video properties
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    fps = cap.get(cv2.CAP_PROP_FPS)
    if fps == 0:
        fps = 30.0

    fourcc = cv2.VideoWriter_fourcc(*'mp4v')
    out = cv2.VideoWriter(str(output_video), fourcc, fps, (width, height))

    frame_idx = 0
    while True:
        ret, frame = cap.read()
        if not ret:
            break
        frame_idx += 1

        # Fallback log data for the frame
        frame_data = logs.get(frame_idx, None)

        if frame_data:
            # Render tracked objects (bboxes + TTC)
            pt_context = frame_data.get("passthrough_context", {})
            tracked_objects = pt_context.get("tracked_objects", [])
            for obj in tracked_objects:
                bbox = obj.get("bbox", [])
                if len(bbox) == 4:
                    x1, y1, x2, y2 = [int(v) for v in bbox]
                    class_name = obj.get("class_name", "obj")
                    track_id = obj.get("track_id", 0)
                    kinematics = obj.get("kinematics", {})
                    ttc = kinematics.get("ttc", 99.9)
                    is_cut_in = kinematics.get("is_cut_in", False)
                    hazard = kinematics.get("hazard_level", "safe")

                    # Choose color based on hazard level
                    if class_name == "speed_sign":
                        color = (255, 0, 0) # Blue in BGR
                    elif hazard == "critical":
                        color = (0, 0, 255) # Red
                    elif hazard == "warning":
                        color = (0, 165, 255) # Orange
                    else:
                        color = (0, 255, 0) # Green

                    if is_cut_in:
                        color = (0, 0, 255)

                    cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
                    
                    if class_name == "speed_sign":
                        extra = obj.get("extra_info", {})
                        speed_val = extra.get("speed_value", "Unknown") if extra else "Unknown"
                        label = f"Speed Limit: {speed_val} km/h"
                        cv2.putText(frame, label, (x1, max(y1 - 10, 0)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)
                    else:
                        label = f"ID:{track_id} {class_name} TTC:{ttc:.1f}s"
                        cv2.putText(frame, label, (x1, max(y1 - 10, 0)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)
                        if is_cut_in:
                            cv2.putText(frame, "CUT-IN!", (x1, y1 - 25), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 255), 2)

            # Render overall metrics on top left
            decision_matrix = frame_data.get("decision_matrix", {})
            active_event = decision_matrix.get("active_event", "none")
            
            y_offset = 30
            if active_event != "none":
                cv2.putText(frame, f"EVENT: {active_event}", (10, y_offset), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2)
                y_offset += 30
            
            ttc_closest = pt_context.get("ttc_closest", 99.9)
            cv2.putText(frame, f"Min TTC: {ttc_closest:.1f}s", (10, y_offset), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
            y_offset += 30

        out.write(frame)

    cap.release()
    out.release()
    print(f"Rendered video saved to {output_video}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--video", type=Path, required=True, help="Path to raw source video")
    parser.add_argument("--log", type=Path, required=True, help="Path to telemetry log (jsonl)")
    parser.add_argument("--out", type=Path, required=True, help="Path to output video")
    args = parser.parse_args()
    render_video(args.video, args.log, args.out)
