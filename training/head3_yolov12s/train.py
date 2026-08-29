from ultralytics.models.yolo.detect.train import DetectionTrainer
from ultralytics.nn.tasks import DetectionModel
from hydranet import HydraNet
import torch
import os

class HydraNetTrainer(DetectionTrainer):
    def get_model(self, cfg=None, weights=None, verbose=True):
        """
        Bắt cóc (Override) hàm khởi tạo model của Ultralytics.
        Thay vì load YOLOv12 gốc, chúng ta sẽ load HydraNet với Head 3 đã được tinh chỉnh.
        """
        print("🚀 [HydraNet] Hijacking Ultralytics Trainer to use Custom HydraNet!")
        model = HydraNet(freeze_backbone=True)
        # Chuyển các thuộc tính metadata sang Device hiện tại để Loss Function không bị lỗi
        device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
        model.stride = model.stride.to(device)
        return model

    def build_dataset(self, img_path, mode="train", batch=None):
        """
        Đảm bảo Dataset được build đúng chuẩn Ultralytics.
        """
        return super().build_dataset(img_path, mode, batch)

if __name__ == '__main__':
    # Các tham số huấn luyện
    overrides = {
        'model': 'yolov8n.yaml', # Dummy model
        'data': 'data/RoadWatch_Dataset/traffic_signs_filtered/dataset.yaml',
        'epochs': 100, # Actual training epochs
        'warmup_epochs': 0.0,
        'imgsz': 1280,
        'batch': 4, # Batch 4 should be safe for 12GB VRAM at 1280 imgsz
        'project': os.path.abspath('training/head3_yolov12s/runs'),
        'name': 'hydranet_head3_yolov12s',
        'workers': 4,
        'val': True,
        'device': '0' if torch.cuda.is_available() else 'cpu'
    }

    # Khởi tạo Custom Trainer và chạy!
    trainer = HydraNetTrainer(overrides=overrides)
    trainer.train()
