import argparse
import json
import cv2
import sys
from pathlib import Path

# Add edge_agent to sys.path so we can import src.Layer1
edge_agent_dir = Path(__file__).parent.parent
if str(edge_agent_dir) not in sys.path:
    sys.path.insert(0, str(edge_agent_dir))

from src.Layer1.perception import PerceptionModel

def render_frame(frame, output, da_mask=None, ll_mask=None):
    """Draw bounding boxes and lanes on the frame."""
    import numpy as np
    
    if da_mask is not None and ll_mask is not None:
        # Create color mask
        color_area = np.zeros((frame.shape[0], frame.shape[1], 3), dtype=np.uint8)
        color_area[da_mask == 1] = [0, 255, 0]   # Drivable area = Green in BGR
        color_area[ll_mask == 1] = [0, 0, 255]   # Lane line = Red in BGR
        
        # Blend
        color_mask = np.mean(color_area, 2)
        frame[color_mask != 0] = frame[color_mask != 0] * 0.5 + color_area[color_mask != 0] * 0.5
        frame = frame.astype(np.uint8)
    else:
        # Fallback to points if no masks provided
        if output.lanes:
            for x, y in output.lanes.left_lane:
                cv2.circle(frame, (int(x), int(y)), 2, (0, 255, 0), -1)
            for x, y in output.lanes.right_lane:
                cv2.circle(frame, (int(x), int(y)), 2, (0, 0, 255), -1)
            
    # Draw objects
    for obj in output.objects:
        x1, y1, x2, y2 = map(int, obj.bbox)
        label = f"{obj.class_name} {obj.confidence:.2f} d:{obj.depth_z:.1f}m"
        cv2.rectangle(frame, (x1, y1), (x2, y2), (255, 0, 0), 2)
        cv2.putText(frame, label, (x1, y1 - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 0, 0), 2)
    return frame

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=str, required=True)
    parser.add_argument("--output-jsonl", type=str, required=True)
    parser.add_argument("--weights", type=str, required=True)
    parser.add_argument("--yolopv2-dir", type=str, default="src/Layer1/vendor/YOLOPv2")
    args = parser.parse_args()

    source_path = Path(args.source)
    out_jsonl = Path(args.output_jsonl)
    out_mp4 = out_jsonl.with_suffix(".mp4")

    print(f"Loading PerceptionModel from {args.weights}")
    try:
        model = PerceptionModel(weights_path=args.weights, yolopv2_dir=args.yolopv2_dir)
    except Exception as e:
        print(f"Failed to load model: {e}")
        import sys; sys.exit(1)

    cap = cv2.VideoCapture(str(source_path))
    if not cap.isOpened():
        print(f"Failed to open video: {source_path}")
        return

    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

    # Note: Using mp4v codec
    fourcc = cv2.VideoWriter_fourcc(*'mp4v')
    writer = cv2.VideoWriter(str(out_mp4), fourcc, fps, (width, height))

    frame_id = 0
    with out_jsonl.open("w", encoding="utf-8") as f_jsonl:
        while True:
            ret, frame = cap.read()
            if not ret:
                break
                
            output, da_mask, ll_mask = model.predict(frame, frame_id=frame_id, return_masks=True)
            f_jsonl.write(output.model_dump_json() + "\n")
            
            rendered_frame = render_frame(frame, output, da_mask, ll_mask)
            writer.write(rendered_frame)
            
            frame_id += 1
            if frame_id % 30 == 0:
                print(f"Processed {frame_id} frames...")

    cap.release()
    writer.release()
    print(f"Finished processing {frame_id} frames.")

if __name__ == "__main__":
    main()
