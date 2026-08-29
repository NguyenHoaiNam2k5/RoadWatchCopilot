import torch
import torch.nn as nn
from ultralytics.nn.modules.head import Detect

class HydraNet(nn.Module):
    def __init__(self, yolov12_weights='yolov12l.pt', freeze_backbone=True):
        super().__init__()

        # --- Metadata BẮT BUỘC cho Ultralytics v8DetectionLoss ---
        self.nc = 4
        self.reg_max = 16
        self.stride = torch.tensor([8.0]) # Head 2 kết nối với C3 có stride = 8
        self.names = {0: 'red', 1: 'yellow', 2: 'green', 3: 'none'}

        # Giả lập args cho hàm Loss
        class DummyArgs:
            pass
        self.args = DummyArgs()
        self.args.bce_pos_weight = 1.0
        self.args.bce_pos_weight = 1.0 # default

        print(f"Loading YOLOv12 Backbone from {yolov12_weights}...")
        self.backbone = self._build_yolov12_backbone()

        # ĐÓNG BĂNG BACKBONE (Freeze)
        if freeze_backbone:
            self._freeze_backbone()

        # Khởi tạo các Task Heads
        self.head2 = Detect(nc=self.nc, ch=[512]) # YOLOv12-L C3 có 512 channels
        self.head2.stride = self.stride
        self.head2.bias_init() # Khởi tạo biases để giảm sốc loss


        # Ultralytics v8DetectionLoss expects model.model[-1] to be the detection head
        self.model = [self.head2]

    def _build_yolov12_backbone(self):
        """
        Tải Backbone thực tế từ YOLOv12-L (từ Layer 0 đến Layer 9).
        """
        from ultralytics import YOLO
        yolo_model = YOLO('yolo12l.pt')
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
