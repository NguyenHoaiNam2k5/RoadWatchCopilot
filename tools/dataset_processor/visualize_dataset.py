import os
import cv2
import numpy as np
import random
from pathlib import Path
import argparse

DATA_DIR = Path("/home/t9/code/P-162/data/RoadWatch_Dataset")
OUT_DIR = Path("/home/t9/code/P-162/data/visualization")
# Ảnh BDD100k gốc. DATA_DIR/images/bdd100k/ tồn tại nhưng RỖNG — hai hàm
# visualize_head4/head5 cũ trỏ vào đó nên chạy không ra file nào mà cũng
# không báo lỗi.
BDD_IMAGES = Path("/home/t9/code/P-162/data/raw/bdd100k_images_100k/images")


def visualize_bdd_masks(split="train", num_samples=8, alpha=0.45):
    """Phủ vùng màu drivable + vạch kẻ đường lên ảnh BDD100k để kiểm tra nhãn.

    Vẽ cả hai mask trong CÙNG một ảnh, theo đúng thứ tự ưu tiên dự kiến dùng
    cho yolo26s-sem: vạch kẻ nằm TRÊN mặt đường nên vẽ đè lên drivable.

        xanh lá  = làn đang đi   (masks_drivable == 1)
        xanh lam = làn khác      (masks_drivable == 2)
        đỏ       = vạch kẻ đường (masks_lanes == 255)
    """
    print(f"Visualizing BDD masks ({split}) ...")
    out = OUT_DIR / f"bdd_masks_{split}"
    out.mkdir(parents=True, exist_ok=True)

    # DÙNG BẢN GỐC. masks_drivable/ đã trích bị XOAY VÒNG giá trị
    # (gốc 0->1, 1->2, 2->0) nên 1 lại là nền chứ không phải làn đang đi.
    drv_dir = Path("/home/t9/code/P-162/data/raw/bdd100k_drivable_maps/labels") / split
    lane_dir = DATA_DIR / "masks_lanes" / split
    if not drv_dir.exists() or not lane_dir.exists():
        print(f"  KHÔNG thấy {drv_dir} hoặc {lane_dir}")
        return

    # File gốc có hậu tố "_drivable_id" trong tên; ảnh jpg thì không.
    SUFFIX = "_drivable_id"
    pairs = [(p, p.stem[:-len(SUFFIX)] if p.stem.endswith(SUFFIX) else p.stem)
             for p in drv_dir.glob("*.png")]
    samples = random.sample(pairs, min(num_samples, len(pairs)))

    written = 0
    for drv_path, stem in samples:
        img_path = BDD_IMAGES / split / f"{stem}.jpg"
        if not img_path.is_file():
            continue
        img = cv2.imread(str(img_path))
        drv = cv2.imread(str(drv_path), cv2.IMREAD_GRAYSCALE)
        lane = cv2.imread(str(lane_dir / f"{stem}.png"), cv2.IMREAD_GRAYSCALE)
        if img is None or drv is None or lane is None:
            continue

        overlay = np.zeros_like(img)
        overlay[drv == 1] = (0, 255, 0)      # BGR: làn đang đi
        overlay[drv == 2] = (255, 100, 0)    # làn khác
        blended = cv2.addWeighted(img, 1 - alpha, overlay, alpha, 0)
        # Vạch kẻ vẽ ĐẶC, đè lên trên: chỉ 2.4% pixel, pha mờ sẽ không thấy.
        blended[lane == 255] = (0, 0, 255)

        for i, (txt, col) in enumerate([("lan dang di", (0, 255, 0)),
                                        ("lan khac", (255, 100, 0)),
                                        ("vach ke duong", (0, 0, 255))]):
            y = 24 + i * 26
            cv2.rectangle(blended, (10, y - 14), (30, y + 4), col, -1)
            cv2.putText(blended, txt, (38, y), cv2.FONT_HERSHEY_SIMPLEX,
                        0.6, (255, 255, 255), 2)
        cv2.imwrite(str(out / f"{stem}.jpg"), blended)
        written += 1
    # In số THỰC SỰ ghi, không phải số mẫu lấy — nếu lệch là có file không khớp.
    print(f"  -> {out} ({written}/{len(samples)} ảnh ghi được)")

def draw_boxes(img, txt_path, class_names=None):
    if not txt_path.exists():
        return img

    h, w = img.shape[:2]
    with open(txt_path, 'r') as f:
        lines = f.readlines()

    # TT100K là ảnh 2048px còn biển báo chỉ ~36px: cỡ chữ 0.5 / nét 1 vẽ ra
    # không đọc nổi. Cho nét và chữ giãn theo chiều rộng ảnh.
    scale = max(1.0, w / 900)
    thick = max(2, int(2 * scale))
    font_scale = 0.55 * scale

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

        cv2.rectangle(img, (x1, y1), (x2, y2), color, thick)
        label = str(cls_id) if class_names is None else class_names.get(cls_id, str(cls_id))
        # Nền đặc sau chữ để đọc được trên mọi nền ảnh.
        (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, font_scale, thick)
        ty = max(y1 - 6, th + 4)
        cv2.rectangle(img, (x1, ty - th - 4), (x1 + tw + 6, ty + 4), color, -1)
        cv2.putText(img, label, (x1 + 3, ty), cv2.FONT_HERSHEY_SIMPLEX,
                    font_scale, (0, 0, 0), thick)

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

def visualize_yolo_dataset(dataset, split="train", num_samples=20, require_class=None):
    """Vẽ nhãn lên ảnh cho BẤT KỲ dataset YOLO nào trong DATA_DIR.

    Dùng được cho mọi bộ có cấu trúc chuẩn images/<split> + labels/<split> +
    dataset.yaml. Tên class đọc từ dataset.yaml nên overlay hiển thị đúng chữ.

    require_class: chỉ lấy ảnh có chứa class này (theo tên). Cần khi muốn soi
    class hiếm — lấy ngẫu nhiên sẽ hầu như không bao giờ trúng.
    """
    print(f"Visualizing {dataset}/{split}" +
          (f" (chỉ ảnh có '{require_class}')" if require_class else "") + " ...")
    suffix = f"_{require_class}" if require_class else ""
    out = OUT_DIR / f"{dataset}_{split}{suffix}"
    out.mkdir(parents=True, exist_ok=True)

    img_dir = DATA_DIR / dataset / "images" / split
    label_dir = DATA_DIR / dataset / "labels" / split

    import yaml
    yaml_path = DATA_DIR / dataset / "dataset.yaml"
    class_names = None
    if yaml_path.exists():
        with open(yaml_path, 'r') as f:
            class_names = yaml.safe_load(f).get('names', None)

    if not label_dir.exists():
        print(f"  KHÔNG thấy {label_dir}")
        return
    labels = [f for f in label_dir.glob("*.txt") if os.path.getsize(f) > 0]

    if require_class is not None and class_names:
        want = {i for i, n in class_names.items() if n == require_class}
        if not want:
            print(f"  class '{require_class}' không có trong dataset.yaml")
            return
        labels = [f for f in labels
                  if want & {int(l.split()[0]) for l in f.read_text().split("\n") if l.strip()}]
        print(f"  {len(labels)} ảnh chứa '{require_class}'")

    samples = random.sample(labels, min(num_samples, len(labels)))
    for txt in samples:
        img_path = img_dir / (txt.stem + ".jpg")
        if img_path.exists():
            res = draw_boxes(cv2.imread(str(img_path)), txt, class_names)
            cv2.imwrite(str(out / (txt.stem + ".jpg")), res)
    print(f"  -> {out} ({len(samples)} ảnh)")


def visualize_head3(num_samples=20, dataset="traffic_signs_vn", split="train"):
    """Giữ lại cho tương thích ngược — gọi visualize_yolo_dataset."""
    visualize_yolo_dataset(dataset, split, num_samples)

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
