import torch
import torch.nn as nn
from ultralytics.nn.modules.head import Detect

class HydraNet(nn.Module):
    def __init__(self, yolov12_weights='yolo12s.pt', freeze_backbone=True):
        super().__init__()

        # --- Metadata BẮT BUỘC cho Ultralytics v8DetectionLoss ---
        self.nc = 38
        self.reg_max = 16
        self.stride = torch.tensor([8.0]) # Head 3 kết nối với C3 có stride = 8

        import yaml
        with open('data/RoadWatch_Dataset/traffic_signs_filtered/dataset.yaml', 'r') as f:
            self.names = yaml.safe_load(f)['names']

        # Giả lập args cho hàm Loss
        class DummyArgs:
            pass
        self.args = DummyArgs()
        self.args.bce_pos_weight = 1.0
        self.args.bce_pos_weight = 1.0 # default

        print(f"Loading YOLOv12 Backbone from {yolov12_weights}...")
        self.backbone = self._build_yolov12_backbone(yolov12_weights)

        # ĐÓNG BĂNG BACKBONE (Freeze)
        if freeze_backbone:
            self._freeze_backbone()

        # Chạy thử 1 Dummy input để tự động lấy số channels của C3
        dummy_input = torch.zeros(1, 3, 640, 640)
        curr = dummy_input
        with torch.no_grad():
            for i, layer in enumerate(self.backbone):
                curr = layer(curr)
                if i == 4:
                    c3_channels = curr.shape[1]
                    break

        print(f"Dynamically calculated C3 channels: {c3_channels}")

        # Khởi tạo các Task Heads tự động khớp với số channels
        self.head2 = Detect(nc=self.nc, ch=[c3_channels])
        self.head2.stride = self.stride
        self.head2.bias_init() # Khởi tạo biases để giảm sốc loss


        # Ultralytics v8DetectionLoss expects model.model[-1] to be the detection head
        self.model = [self.head2]

    def _build_yolov12_backbone(self, weights='yolo12s.pt'):
        """
        Tải Backbone thực tế.
        """
        from ultralytics import YOLO
        yolo_model = YOLO(weights)

        # Lấy 10 layer đầu tiên (Backbone + SPPF)
        return nn.ModuleList(yolo_model.model.model[:10])

    def loss(self, batch, preds=None):
        """Compute loss for validation/training."""
        if getattr(self, 'criterion', None) is None:
            from ultralytics.utils.loss import v8DetectionLoss
            self.criterion = v8DetectionLoss(self)

        if preds is None:
            preds = self(batch["img"])
        return self.criterion(preds, batch)

    def _freeze_backbone(self):
        print("❄️ Freezing YOLOv12 Backbone parameters...")
        for param in self.backbone.parameters():
            param.requires_grad = False

    def forward(self, x, *args, **kwargs):
        if isinstance(x, dict):
            # Training mode: x is a batch dictionary (Ultralytics trainer behavior)
            return self.loss(x)

        """
        Forward Pass của HydraNet.
        """
        # Trích xuất đặc trưng qua Backbone
        C3, C4, C5 = None, None, None
        curr = x
        for i, layer in enumerate(self.backbone):
            curr = layer(curr)
            if i == 4:
                C3 = curr
            elif i == 6:
                C4 = curr
            elif i == 8:
                C5 = curr

        # Khi train bằng Ultralytics, hàm Loss YÊU CẦU trả về Tuple ( [head_out], None )
        # Nếu đang train:
        if self.training:
            head2_out = self.head2([C3])
            return head2_out

        # Nếu đang Eval/Inference
        # self.head2([C3]) sẽ trả về Tensor outputs trong Eval mode
        outputs = self.head2([C3])
        return outputs

if __name__ == "__main__":
    model = HydraNet(freeze_backbone=True)
    dummy_input = torch.randn(2, 3, 640, 640)
    outputs = model(dummy_input)
    print("HydraNet Forward Pass Success!")
