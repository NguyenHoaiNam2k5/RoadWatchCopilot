import os
import json
import cv2
import numpy as np
from pathlib import Path
from multiprocessing import Pool
import shutil
import argparse
from tqdm import tqdm

RAW_DIR = Path("/home/t9/code/P-162/data/raw")
OUT_DIR = Path("/home/t9/code/P-162/data/RoadWatch_Dataset")

# Categories mapping
HEAD1_MAP = {
    "car": 0, "truck": 0, "bus": 0, "van": 0, "train": 0, "vehicle": 0,
    "pedestrian": 1,
    "rider": 2, "motorcycle": 2,
    "bicycle": 3
}

HEAD2_MAP = {
    "red": 0, "traffic_light_red": 0,
    "yellow": 1, "traffic_light_yellow": 1,
    "green": 2, "traffic_light_green": 2,
    "none": 3, "traffic_light_none": 3,
    "na": 3
}

# TT100K 45 core classes
TT100K_45 = [
    "pn", "pne", "i5", "pnl", "vi1", "pnr", "w55", "w32", "pl120", "pm20", 
    "pl20", "pm55", "pl100", "pl50", "pl80", "pl40", "pl30", "pl60", "pl70", 
    "w59", "w57", "w13", "w14", "pbp", "pnu", "m1", "m2", "m3", "mr", 
    "w47", "w46", "w45", "w34", "w38", "w16", "w18", "p11", "pm30", 
    "pm10", "pm15", "p27", "p26", "p23", "p5", "p3"
] # Note: Simplified subset. If real subset varies, we map dynamically or use a known list.
TT100K_CLASS_TO_ID = {cls: idx for idx, cls in enumerate(TT100K_45)}

def setup_directories():
    for head in ["labels_objects", "labels_traffic_lights", "labels_traffic_signs", "masks_drivable", "masks_lanes"]:
        for split in ["train", "val"]:
            (OUT_DIR / head / split).mkdir(parents=True, exist_ok=True)

def create_symlinks():
    print("Creating symlinks for images...")
    (OUT_DIR / "images/bdd100k").mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "images/tt100k").mkdir(parents=True, exist_ok=True)
    
    # BDD100K Images
    for split in ["train", "val"]:
        src = RAW_DIR / f"bdd100k_images_100k/100k/{split}"
        dst = OUT_DIR / f"images/bdd100k/{split}"
        if not dst.exists() and src.exists():
            os.symlink(src, dst)
            
    # TT100K Images
    for tt_split, out_split in [("train", "train"), ("test", "val")]:
        src = RAW_DIR / f"tt100k_2021/{tt_split}"
        dst = OUT_DIR / f"images/tt100k/{out_split}"
        if not dst.exists() and src.exists():
            os.symlink(src, dst)

def to_yolo(x1, y1, x2, y2, img_w, img_h):
    w = x2 - x1
    h = y2 - y1
    cx = x1 + w / 2.0
    cy = y1 + h / 2.0
    return cx / img_w, cy / img_h, w / img_w, h / img_h

def process_bdd_json(json_path, split, subset_mode=False):
    try:
        with open(json_path, 'r') as f:
            data = json.load(f)
        
        # In BDD100k, some formats are dicts, some are lists.
        if isinstance(data, list) and len(data) > 0:
            data = data[0] # taking the first frame

        img_name = data.get('name', Path(json_path).stem)
        img_w, img_h = 1280, 720 # BDD100k default resolution
        
        obj_labels = []
        tl_labels = []
        polylines = []

        frames = data.get('frames', [])
        objects = []
        if frames:
            objects = frames[0].get('objects', [])
        else:
            objects = data.get('labels', []) # Alternative format
            
        for obj in objects:
            cat = obj.get('category', '').lower()
            
            # Poly2D for Lane
            if 'poly2d' in obj:
                poly = obj['poly2d']
                if isinstance(poly, list):
                    if len(poly) > 0 and isinstance(poly[0], dict) and 'vertices' in poly[0]:
                        for p in poly:
                            polylines.append(np.array(p['vertices'], dtype=np.int32))
                    elif len(poly) > 0 and isinstance(poly[0], list):
                        # Format: [[x, y, "L"], [x, y, "L"]]
                        try:
                            vertices = [[float(pt[0]), float(pt[1])] for pt in poly if len(pt) >= 2]
                            if vertices:
                                polylines.append(np.array(vertices, dtype=np.int32))
                        except Exception as e:
                            pass

            # Box2D for Head 1 & 2
            if 'box2d' in obj:
                box = obj['box2d']
                cx, cy, w, h = to_yolo(box['x1'], box['y1'], box['x2'], box['y2'], img_w, img_h)
                
                # Head 1
                if cat in HEAD1_MAP:
                    obj_labels.append(f"{HEAD1_MAP[cat]} {cx:.6f} {cy:.6f} {w:.6f} {h:.6f}")
                
                # Head 2
                if cat == "traffic light":
                    attrs = obj.get('attributes', {})
                    color = attrs.get('trafficLightColor', 'none').lower()
                    if color in HEAD2_MAP:
                        tl_labels.append(f"{HEAD2_MAP[color]} {cx:.6f} {cy:.6f} {w:.6f} {h:.6f}")

        # Save Head 1
        with open(OUT_DIR / f"labels_objects/{split}/{img_name}.txt", 'w') as f:
            f.write("\n".join(obj_labels))
            
        # Save Head 2
        with open(OUT_DIR / f"labels_traffic_lights/{split}/{img_name}.txt", 'w') as f:
            f.write("\n".join(tl_labels))
            
        # Save Head 5
        mask_lane_path = OUT_DIR / f"masks_lanes/{split}/{img_name}.png"
        mask = np.zeros((img_h, img_w), dtype=np.uint8)
        if polylines:
            cv2.polylines(mask, polylines, isClosed=False, color=255, thickness=4)
        cv2.imwrite(str(mask_lane_path), mask)

    except Exception as e:
        print(f"Error processing BDD JSON {json_path}: {e}")

def process_drivable_mask(mask_path, split):
    try:
        mask = cv2.imread(str(mask_path), cv2.IMREAD_GRAYSCALE)
        if mask is None:
            return
            
        # Remap: 0->1, 1->2, 2->0
        new_mask = np.zeros_like(mask)
        new_mask[mask == 0] = 1 # Direct
        new_mask[mask == 1] = 2 # Alternative
        new_mask[mask == 2] = 0 # Background
        # BDD might use 255 for background sometimes, let's map it to 0 as well
        new_mask[mask == 255] = 0
        
        # Save
        # Filename is typically like `0000f77c-6257be58_drivable_id.png` -> `0000f77c-6257be58.png`
        img_name = Path(mask_path).name.replace("_drivable_id", "")
        cv2.imwrite(str(OUT_DIR / f"masks_drivable/{split}/{img_name}"), new_mask)
    except Exception as e:
        print(f"Error processing drivable mask {mask_path}: {e}")

def process_bdd(subset=None):
    print("Processing BDD100K Labels (Head 1, 2, 5)...")
    json_args = []
    for split in ["train", "val"]:
        json_dir = RAW_DIR / f"bdd100k_labels/100k/{split}"
        if json_dir.exists():
            files = list(json_dir.glob("*.json"))
            if subset: files = files[:subset]
            for f in files:
                json_args.append((f, split, subset is not None))
                
    if json_args:
        with Pool() as pool:
            pool.starmap(process_bdd_json, json_args)

    print("Processing BDD100K Drivable Maps (Head 4)...")
    mask_args = []
    for split in ["train", "val"]:
        mask_dir = RAW_DIR / f"bdd100k_drivable_maps/labels/{split}"
        if mask_dir.exists():
            files = list(mask_dir.glob("*_drivable_id.png"))
            if subset: files = files[:subset]
            for f in files:
                mask_args.append((f, split))
                
    if mask_args:
        with Pool() as pool:
            pool.starmap(process_drivable_mask, mask_args)

def process_tt100k():
    print("Processing TT100K Labels (Head 3)...")
    ann_path = RAW_DIR / "tt100k_2021/annotations_all.json"
    if not ann_path.exists():
        print("TT100K annotations not found!")
        return
        
    with open(ann_path, 'r') as f:
        data = json.load(f)
        
    imgs = data.get('imgs', {})
    for img_id, img_data in tqdm(imgs.items()):
        path = img_data.get('path', '')
        if 'train/' in path:
            split = 'train'
        elif 'test/' in path:
            split = 'val'
        else:
            continue
            
        objects = img_data.get('objects', [])
        ts_labels = []
        # TT100k image sizes vary, typically 2048x2048
        img_w = 2048 # Default for TT100K if not present
        img_h = 2048
        
        for obj in objects:
            cat = obj.get('category', '').lower()
            if cat in TT100K_CLASS_TO_ID:
                box = obj.get('bbox', {})
                xmin = box.get('xmin', 0)
                ymin = box.get('ymin', 0)
                xmax = box.get('xmax', 0)
                ymax = box.get('ymax', 0)
                
                cx, cy, w, h = to_yolo(xmin, ymin, xmax, ymax, img_w, img_h)
                ts_labels.append(f"{TT100K_CLASS_TO_ID[cat]} {cx:.6f} {cy:.6f} {w:.6f} {h:.6f}")
                
        if ts_labels:
            img_name = Path(path).stem
            with open(OUT_DIR / f"labels_traffic_signs/{split}/{img_name}.txt", 'w') as f:
                f.write("\n".join(ts_labels))

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--subset", type=int, help="Process only a subset of files (for testing)")
    args = parser.parse_args()
    
    setup_directories()
    create_symlinks()
    process_bdd(args.subset)
    process_tt100k()
    print("Dataset Preparation Completed!")
