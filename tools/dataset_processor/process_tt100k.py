import json
import os
import shutil
from pathlib import Path

# Cấu hình đường dẫn
RAW_DIR = "/home/t9/code/P-162/data/raw/tt100k_2021"
ANNOTATIONS_FILE = os.path.join(RAW_DIR, "annotations_all.json")
OUTPUT_DIR = "/home/t9/code/P-162/data/RoadWatch_Dataset/traffic_signs_filtered"

# Danh sách 45 class cốt lõi (từ giai_nghia.txt) không phải dạng số
CORE_CLASSES = [
    'pne', 'pnl', 'pnr', 'pnu', 'pn', 'p26', 'pbp', 'p12', 'ps', 'pg', 'p5', 'p6', 'p27', 'p3',
    'p10', 'p11', 'p19', 'p23', 'w13', 'w32', 'w55', 'w57', 'w59', 'wo',
    'i2', 'i4', 'i5', 'io', 'mr', 'ip'
]

# Thêm top class có số lượng lớn không nằm trong list trên
EXTRA_CLASSES = ['i2r', 'i4l']

# Mapping gộp các biển báo dạng số
GROUP_MAPPING = {}

# Đọc annotation để xây dựng mapping cho các class số
with open(ANNOTATIONS_FILE, 'r') as f:
    data = json.load(f)

all_types = data['types']
for t in all_types:
    if t.startswith('pl') and any(char.isdigit() for char in t): # speed limit
        GROUP_MAPPING[t] = 'speed_limit'
    elif t.startswith('pm') and any(char.isdigit() for char in t): # weight limit
        GROUP_MAPPING[t] = 'weight_limit'
    elif t.startswith('ph') and any(char.isdigit() for char in t): # height limit
        GROUP_MAPPING[t] = 'height_limit'
    elif t.startswith('pw') and any(char.isdigit() for char in t): # width limit
        GROUP_MAPPING[t] = 'width_limit'
    elif t.startswith('pr') and any(char.isdigit() for char in t): # axle load limit
        GROUP_MAPPING[t] = 'axle_load_limit'
    elif t.startswith('il') and any(char.isdigit() for char in t): # min speed limit
        GROUP_MAPPING[t] = 'min_speed_limit'

# Danh sách tất cả các nhãn hợp lệ sau khi mapping
valid_original_classes = set(CORE_CLASSES + EXTRA_CLASSES + list(GROUP_MAPPING.keys()))

# Xây dựng danh sách class cuối cùng cho YOLO
final_classes = set(CORE_CLASSES + EXTRA_CLASSES + list(set(GROUP_MAPPING.values())))
# Fix: gộp pbp và p12 (cấm còi), io và mr (vòng xuyến) nếu cần, nhưng theo giai_nghia.txt ta giữ nguyên tên hoặc gộp.
# Tạm thời cứ cho ra các tên độc lập.
# Sort để tạo ID cố định
FINAL_CLASSES_LIST = sorted(list(final_classes))
CLASS_TO_ID = {name: i for i, name in enumerate(FINAL_CLASSES_LIST)}

def convert_to_yolo(bbox, img_width, img_height):
    x_min = bbox['xmin']
    y_min = bbox['ymin']
    x_max = bbox['xmax']
    y_max = bbox['ymax']

    # Calculate center coordinates and width/height
    x_center = (x_min + x_max) / 2.0
    y_center = (y_min + y_max) / 2.0
    width = x_max - x_min
    height = y_max - y_min

    # Normalize
    x_center /= img_width
    y_center /= img_height
    width /= img_width
    height /= img_height

    return x_center, y_center, width, height

def main():
    # Tạo thư mục output
    for split in ['train', 'val']:
        os.makedirs(os.path.join(OUTPUT_DIR, 'images', split), exist_ok=True)
        os.makedirs(os.path.join(OUTPUT_DIR, 'labels', split), exist_ok=True)

    print(f"Bắt đầu xử lý {len(data['imgs'])} ảnh...")

    processed_count = 0
    copied_count = 0
    box_count = 0

    for img_id, img_info in data['imgs'].items():
        processed_count += 1
        if processed_count % 1000 == 0:
            print(f"Đã duyệt {processed_count} ảnh...")

        rel_path = img_info['path'] # e.g. "train/12345.jpg", "test/12345.jpg", "other/12345.jpg"
        split_dir = rel_path.split('/')[0]

        # Chỉ xử lý train và test (sẽ map test -> val)
        if split_dir not in ['train', 'test']:
            continue

        target_split = 'val' if split_dir == 'test' else 'train'
        src_img_path = os.path.join(RAW_DIR, rel_path)

        if not os.path.exists(src_img_path):
            continue

        objects = img_info.get('objects', [])
        yolo_lines = []

        for obj in objects:
            orig_cat = obj['category']

            if orig_cat not in valid_original_classes:
                continue

            # Áp dụng rule gộp class
            final_cat = GROUP_MAPPING.get(orig_cat, orig_cat)
            class_id = CLASS_TO_ID[final_cat]

            # Kích thước ảnh chuẩn của TT100K là 2048x2048
            img_width, img_height = 2048, 2048

            bbox = obj['bbox']
            # Kiểm tra bbox hợp lệ
            if bbox['xmin'] >= bbox['xmax'] or bbox['ymin'] >= bbox['ymax']:
                continue

            x_c, y_c, w, h = convert_to_yolo(bbox, img_width, img_height)

            # Clip values to [0, 1]
            x_c = max(0.0, min(1.0, x_c))
            y_c = max(0.0, min(1.0, y_c))
            w = max(0.0, min(1.0, w))
            h = max(0.0, min(1.0, h))

            yolo_lines.append(f"{class_id} {x_c:.6f} {y_c:.6f} {w:.6f} {h:.6f}")
            box_count += 1

        # Nếu có ít nhất 1 object hợp lệ thì mới copy ảnh và lưu label
        if len(yolo_lines) > 0:
            filename = os.path.basename(rel_path)
            dst_img_path = os.path.join(OUTPUT_DIR, 'images', target_split, filename)
            dst_lbl_path = os.path.join(OUTPUT_DIR, 'labels', target_split, filename.replace('.jpg', '.txt'))

            # Copy ảnh
            shutil.copy2(src_img_path, dst_img_path)

            # Ghi label
            with open(dst_lbl_path, 'w') as f:
                f.write('\n'.join(yolo_lines))

            copied_count += 1

    # Lưu file classes.txt
    with open(os.path.join(OUTPUT_DIR, 'classes.txt'), 'w') as f:
        f.write('\n'.join(FINAL_CLASSES_LIST))

    # Lưu file dataset.yaml
    yaml_content = f"""path: {OUTPUT_DIR}
train: images/train
val: images/val

names:
"""
    for i, name in enumerate(FINAL_CLASSES_LIST):
        yaml_content += f"  {i}: {name}\n"

    with open(os.path.join(OUTPUT_DIR, 'dataset.yaml'), 'w') as f:
        f.write(yaml_content)

    print("="*40)
    print("HOÀN THÀNH!")
    print(f"Tổng số ảnh được giữ lại: {copied_count}")
    print(f"Tổng số bounding box: {box_count}")
    print(f"Số lượng class cuối cùng: {len(FINAL_CLASSES_LIST)}")
    print(f"Dữ liệu được lưu tại: {OUTPUT_DIR}")

if __name__ == '__main__':
    main()
