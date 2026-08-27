import os
import cv2
import numpy as np
import random
from pathlib import Path
import argparse

DATA_DIR = Path("/home/t9/code/P-162/data/RoadWatch_Dataset")
OUT_DIR = Path("/home/t9/code/P-162/data/visualization")

def draw_boxes(img, txt_path, class_names=None):
    if not txt_path.exists():
        return img

    h, w = img.shape[:2]
    with open(txt_path, 'r') as f:
        lines = f.readlines()
        
    for line in lines:
        parts = line.strip().split()
        if len(parts) < 5: continue
        cls_id = int(parts[0])
        cx, cy, bw, bh = map(float, parts[1:5])
        
        x1 = int((cx - bw / 2) * w)
        y1 = int((cy - bh / 2) * h)
        x2 = int((cx + bw / 2) * w)
        y2 = int((cy + bh / 2) * h)
        
        # Color based on class id
        color = ((cls_id * 50) % 255, (cls_id * 100) % 255, (cls_id * 150) % 255)
        if color == (0,0,0): color = (0, 255, 0)
        
        cv2.rectangle(img, (x1, y1), (x2, y2), color, 2)
        label = str(cls_id) if class_names is None else class_names.get(cls_id, str(cls_id))
        cv2.putText(img, label, (x1, max(y1 - 5, 0)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1)
        
    return img

def visualize_head1(num_samples=20):
    print("Visualizing Head 1 (Objects)...")
    out = OUT_DIR / "head1_objects"
    out.mkdir(parents=True, exist_ok=True)
    
    img_dir = DATA_DIR / "images/bdd100k/train"
    label_dir = DATA_DIR / "labels_objects/train"
    
    if not label_dir.exists(): return
    labels = list(label_dir.glob("*.txt"))
    samples = random.sample(labels, min(num_samples, len(labels)))
    
    class_names = {0: "vehicle", 1: "pedestrian", 2: "motorcycle", 3: "bicycle"}
    
    for txt in samples:
        img_path = img_dir / (txt.stem + ".jpg")
        if img_path.exists():
            img = cv2.imread(str(img_path))
            res = draw_boxes(img, txt, class_names)
            cv2.imwrite(str(out / (txt.stem + ".jpg")), res)

def visualize_head2(num_samples=20):
    print("Visualizing Head 2 (Traffic Lights)...")
    out = OUT_DIR / "head2_traffic_lights"
    out.mkdir(parents=True, exist_ok=True)
    
    img_dir = DATA_DIR / "images/bdd100k/train"
    label_dir = DATA_DIR / "labels_traffic_lights/train"
    
    if not label_dir.exists(): return
    labels = list(label_dir.glob("*.txt"))
    # Filter only those that actually have traffic lights
    valid_labels = [f for f in labels if os.path.getsize(f) > 0]
    samples = random.sample(valid_labels, min(num_samples, len(valid_labels)))
    
    class_names = {0: "red", 1: "yellow", 2: "green", 3: "none"}
    
    for txt in samples:
        img_path = img_dir / (txt.stem + ".jpg")
        if img_path.exists():
            img = cv2.imread(str(img_path))
            res = draw_boxes(img, txt, class_names)
            cv2.imwrite(str(out / (txt.stem + ".jpg")), res)

def visualize_head3(num_samples=20):
    print("Visualizing Head 3 (Traffic Signs - TT100K)...")
    out = OUT_DIR / "head3_traffic_signs"
    out.mkdir(parents=True, exist_ok=True)
    
    img_dir = DATA_DIR / "traffic_signs_filtered/images/train"
    label_dir = DATA_DIR / "traffic_signs_filtered/labels/train"
    
    import yaml
    yaml_path = DATA_DIR / "traffic_signs_filtered/dataset.yaml"
    class_names = None
    if yaml_path.exists():
        with open(yaml_path, 'r') as f:
            data = yaml.safe_load(f)
            class_names = data.get('names', None)

    if not label_dir.exists(): return
    labels = list(label_dir.glob("*.txt"))
    valid_labels = [f for f in labels if os.path.getsize(f) > 0]
    samples = random.sample(valid_labels, min(num_samples, len(valid_labels)))
    
    for txt in samples:
        img_path = img_dir / (txt.stem + ".jpg")
        if img_path.exists():
            img = cv2.imread(str(img_path))
            res = draw_boxes(img, txt, class_names)
            cv2.imwrite(str(out / (txt.stem + ".jpg")), res)

def visualize_head4(num_samples=20):
    print("Visualizing Head 4 (Drivable Area)...")
    out = OUT_DIR / "head4_drivable"
    out.mkdir(parents=True, exist_ok=True)
    
    img_dir = DATA_DIR / "images/bdd100k/train"
    mask_dir = DATA_DIR / "masks_drivable/train"
    
    if not mask_dir.exists(): return
    masks = list(mask_dir.glob("*.png"))
    samples = random.sample(masks, min(num_samples, len(masks)))
    
    for mask_path in samples:
        img_path = img_dir / (mask_path.stem + ".jpg")
        if img_path.exists():
            img = cv2.imread(str(img_path))
            mask = cv2.imread(str(mask_path), cv2.IMREAD_GRAYSCALE)
            
            # Create color overlay
            color_mask = np.zeros_like(img)
            color_mask[mask == 1] = [0, 255, 0] # Direct = Green
            color_mask[mask == 2] = [255, 0, 0] # Alternative = Blue
            
            res = cv2.addWeighted(img, 0.7, color_mask, 0.3, 0)
            cv2.imwrite(str(out / (mask_path.stem + ".jpg")), res)

def visualize_head5(num_samples=20):
    print("Visualizing Head 5 (Lanes)...")
    out = OUT_DIR / "head5_lanes"
    out.mkdir(parents=True, exist_ok=True)
    
    img_dir = DATA_DIR / "images/bdd100k/train"
    mask_dir = DATA_DIR / "masks_lanes/train"
    
    if not mask_dir.exists(): return
    masks = list(mask_dir.glob("*.png"))
    # Filter masks that have some lanes (not all black)
    valid_masks = []
    for m in masks:
        if os.path.getsize(m) > 1000: # heuristic size check
            valid_masks.append(m)
            if len(valid_masks) > num_samples * 2: break
            
    samples = random.sample(valid_masks, min(num_samples, len(valid_masks)))
    
    for mask_path in samples:
        img_path = img_dir / (mask_path.stem + ".jpg")
        if img_path.exists():
            img = cv2.imread(str(img_path))
            mask = cv2.imread(str(mask_path), cv2.IMREAD_GRAYSCALE)
            
            # Overlay lanes in red
            img[mask == 255] = [0, 0, 255]
            cv2.imwrite(str(out / (mask_path.stem + ".jpg")), img)

if __name__ == "__main__":
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    visualize_head1(20)
    visualize_head2(20)
    visualize_head3(20)
    visualize_head4(20)
    visualize_head5(20)
    print(f"Visualizations saved to {OUT_DIR}")
