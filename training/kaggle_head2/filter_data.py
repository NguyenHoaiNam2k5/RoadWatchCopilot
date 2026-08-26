import os
import glob
import random
import shutil

# Paths
SRC_LABELS_TRAIN = '/home/ubuntu/dataset/bdd100k_images_100k/labels/train'
SRC_LABELS_VAL = '/home/ubuntu/dataset/bdd100k_images_100k/labels/val'
SRC_IMAGES_TRAIN = '/home/ubuntu/dataset/bdd100k_images_100k/images/train'
SRC_IMAGES_VAL = '/home/ubuntu/dataset/bdd100k_images_100k/images/val'

DEST_DIR = '/home/ubuntu/dataset/bdd100k_subset'

def filter_and_symlink(split, src_labels, src_images, num_samples):
    print(f"Processing {split} split...")
    label_files = glob.glob(os.path.join(src_labels, '*.txt'))
    
    # Filter empty files
    valid_files = [f for f in label_files if os.path.getsize(f) > 0]
    print(f"Found {len(valid_files)} non-empty labels out of {len(label_files)} total.")
    
    # Sample
    if len(valid_files) > num_samples:
        sampled_files = random.sample(valid_files, num_samples)
    else:
        sampled_files = valid_files
    
    # Create directories
    dest_img_dir = os.path.join(DEST_DIR, 'images', split)
    dest_lbl_dir = os.path.join(DEST_DIR, 'labels', split)
    os.makedirs(dest_img_dir, exist_ok=True)
    os.makedirs(dest_lbl_dir, exist_ok=True)
    
    # Symlink
    for lbl_path in sampled_files:
        basename = os.path.basename(lbl_path)
        img_name = basename.replace('.txt', '.jpg')
        img_path = os.path.join(src_images, img_name)
        
        # Dest paths
        dest_lbl = os.path.join(dest_lbl_dir, basename)
        dest_img = os.path.join(dest_img_dir, img_name)
        
        if os.path.exists(img_path):
            if not os.path.exists(dest_lbl):
                os.symlink(lbl_path, dest_lbl)
            if not os.path.exists(dest_img):
                os.symlink(img_path, dest_img)

if __name__ == '__main__':
    random.seed(42)
    # Clear existing if any
    if os.path.exists(DEST_DIR):
        shutil.rmtree(DEST_DIR)
        
    filter_and_symlink('train', SRC_LABELS_TRAIN, SRC_IMAGES_TRAIN, 15000)
    filter_and_symlink('val', SRC_LABELS_VAL, SRC_IMAGES_VAL, 2000)
    print("Symlinks created successfully in", DEST_DIR)
