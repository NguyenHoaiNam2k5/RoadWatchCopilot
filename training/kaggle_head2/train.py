import os
import torch
from hydranet import HydraNetTrainer

if __name__ == '__main__':
    # Lấy đường dẫn tuyệt đối của file dataset.yaml nằm cùng thư mục này
    current_dir = os.path.dirname(os.path.abspath(__file__))
    data_path = os.path.join(current_dir, 'dataset_subset.yaml')
    
    overrides = {
        'model': 'yolov8n.yaml', 
        'data': data_path, 
        'epochs': 100,
        'warmup_epochs': 0.0,
        'imgsz': 1280,  # Kích thước 1280px chuyên dụng cho đèn giao thông nhỏ
        'batch': 16,    # Đẩy lên 16 cho 1 GPU Tesla T4 (16GB VRAM)
        'project': '/home/ubuntu/runs', # Lưu kết quả trên máy ảo AWS
        'name': 'hydranet_head2_aws',
        'workers': 8,   # Tận dụng 8 vCPUs của EC2 g4dn.2xlarge
        'val': True,
        'device': ','.join(str(i) for i in range(torch.cuda.device_count())) if torch.cuda.is_available() else 'cpu'
    }
    
    print(f"🚀 Bắt đầu huấn luyện với cấu hình Kaggle:")
    print(f"   - Dataset: {data_path}")
    print(f"   - Image Size: {overrides['imgsz']}")
    print(f"   - Batch Size: {overrides['batch']}")
    print(f"   - Lưu model tại: {overrides['project']}/{overrides['name']}")
    print("="*60)
    
    trainer = HydraNetTrainer(overrides=overrides)
    trainer.train()
