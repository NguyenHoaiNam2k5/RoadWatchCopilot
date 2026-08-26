import torch
import torch.nn as nn
from .head2_traffic_light import TrafficLightHead

class HydraNet(nn.Module):
    def __init__(self, yolov12_weights='yolov12l.pt', freeze_backbone=True):
        super().__init__()
        
        print(f"Loading YOLOv12 Backbone from {yolov12_weights}...")
        # Giả lập Backbone YOLOv12-L (Thực tế sẽ load bằng model = YOLO(yolov12_weights).model)
        # Trong Ultralytics, backbone thường là danh sách các layer từ 0 đến 9.
        # Ở đây chúng ta bọc nó lại thành một block riêng biệt.
        self.backbone = self._build_yolov12_backbone()
        
        # ĐÓNG BĂNG BACKBONE (Freeze)
        if freeze_backbone:
            self._freeze_backbone()
            
        # Khởi tạo các Task Heads
        # Head 2: Nhận diện đèn tín hiệu (Nhận C3 với 384 channels)
        self.head2_traffic_light = TrafficLightHead(in_channels=384, num_classes=4)
        
        # TODO: Khởi tạo Head 1, 3, 4, 5
        
    def _build_yolov12_backbone(self):
        """
        Placeholder cho Backbone thực tế từ Ultralytics.
        Thực tế bạn sẽ trích xuất bằng cách: 
        from ultralytics import YOLO
        yolo = YOLO('yolov12l.pt')
        return yolo.model.model[:10] # Lấy từ layer 0 đến layer 9
        """
        return nn.Identity()

    def _freeze_backbone(self):
        """Tiến hành đóng băng toàn bộ tham số của Backbone"""
        print("❄️ Freezing YOLOv12 Backbone parameters...")
        # Nếu dùng backbone thực tế:
        # for param in self.backbone.parameters():
        #     param.requires_grad = False
        pass

    def forward(self, x):
        """
        Quy trình Forward Pass của HydraNet.
        """
        # 1. Chạy ảnh qua Backbone bị đóng băng (Không tính Gradient để tiết kiệm RAM và không làm hỏng weights)
        with torch.no_grad():
            # backbone_features = self.backbone(x)
            # Giả lập trích xuất C3 (Layer 4) và C4 (Layer 6)
            # C3 = backbone_features[4]  # shape: [B, 384, 80, 80]
            # C4 = backbone_features[6]  # shape: [B, 768, 40, 40]
            
            # (MOCK TENSORS CHO MỤC ĐÍCH DEMO)
            B = x.shape[0]
            C3 = torch.randn(B, 384, 80, 80, device=x.device)
            C4 = torch.randn(B, 768, 40, 40, device=x.device)
            
        # 2. Đưa đặc trưng C3, C4 vào các Head (Phần này CÓ tính Gradient để train)
        # Head 2
        head2_cls, head2_reg = self.head2_traffic_light(C3)
        
        return {
            "head2": (head2_cls, head2_reg)
        }

if __name__ == "__main__":
    model = HydraNet(freeze_backbone=True)
    dummy_input = torch.randn(2, 3, 640, 640)
    outputs = model(dummy_input)
    print("HydraNet Forward Pass Success!")
