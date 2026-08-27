from ultralytics.models.yolo.detect.train import DetectionTrainer
from ultralytics.nn.tasks import DetectionModel
from hydranet import HydraNet
import torch
import os

class HydraNetTrainer(DetectionTrainer):
    def get_model(self, cfg=None, weights=None, verbose=True):
        """
        Bắt cóc (Override) hàm khởi tạo model của Ultralytics.
        Thay vì load YOLOv12 gốc, chúng ta sẽ load HydraNet với Head 2 đã được tinh chỉnh.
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
    # Các tham số huấn luyện siêu tốc (Epoch 1 để test)
    overrides = {
        'model': 'yolov8n.yaml', # Dummy model (không quan trọng vì ta đã override model architecture)
        'data': 'training/dataset_head2.yaml', # Chạy từ thư mục gốc dự án P-162
        'epochs': 10,
        'warmup_epochs': 0.0, # Tắt chế độ warmup để học với 100% tốc độ ngay từ đầu
        'imgsz': 1280,
        'batch': 32, # Batch nhỏ cho 1 epoch test
        'project': os.path.abspath('training/backbone_yolov12s/runs'), # Lưu kết quả vào đúng thư mục này
        'name': 'hydranet_yolov12s',
        'workers': 6,
        'val': True,
        'device': '0' if torch.cuda.is_available() else 'cpu'
    }

    # Khởi tạo Custom Trainer và chạy!
    trainer = HydraNetTrainer(overrides=overrides)
    trainer.train()
