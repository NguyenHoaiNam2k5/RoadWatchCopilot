import torch
import torch.nn as nn

class ConvNormAct(nn.Module):
    """Convolution -> BatchNorm -> SiLU activation"""
    def __init__(self, in_channels, out_channels, kernel_size=3, stride=1, padding=1, groups=1):
        super().__init__()
        self.conv = nn.Conv2d(in_channels, out_channels, kernel_size, stride, padding, groups=groups, bias=False)
        self.bn = nn.BatchNorm2d(out_channels)
        self.act = nn.SiLU(inplace=True)

    def forward(self, x):
        return self.act(self.bn(self.conv(x)))

class TrafficLightHead(nn.Module):
    """
    Head 2: Traffic Light Detector (Ultralytics YOLOv12 Detect Head Style)
    Input: [B, 384, 80, 80] (from Backbone C3)
    Output: Decoupled Classification and DFL Regression Tensors
    """
    def __init__(self, in_channels=384, num_classes=4, reg_max=16):
        super().__init__()
        self.num_classes = num_classes
        self.reg_max = reg_max

        # Ultralytics YOLOv12 channel calculation rules
        c2 = max((16, in_channels // 4, self.reg_max * 4))
        c3 = max(in_channels, min(self.num_classes, 100))

        # --- Bounding Box Regression Branch (cv2) ---
        self.cv2 = nn.Sequential(
            ConvNormAct(in_channels, c2, kernel_size=3, stride=1, padding=1),
            ConvNormAct(c2, c2, kernel_size=3, stride=1, padding=1),
            nn.Conv2d(c2, 4 * self.reg_max, kernel_size=1, stride=1, padding=0)
        )

        # --- Classification Branch (cv3) ---
        self.cv3 = nn.Sequential(
            ConvNormAct(in_channels, c3, kernel_size=3, stride=1, padding=1),
            ConvNormAct(c3, c3, kernel_size=3, stride=1, padding=1),
            nn.Conv2d(c3, self.num_classes, kernel_size=1, stride=1, padding=0)
        )

        self._initialize_biases()

    def _initialize_biases(self):
        """Initialize biases for stable early training (Focal Loss prior logic)"""
        import math
        # Initialize class bias assuming sparse objects
        b = self.cv3[-1].bias.view(-1, )
        b.data.fill_(-math.log((1 - 0.01) / 0.01)) # approx -4.59
        self.cv3[-1].bias = torch.nn.Parameter(b.view(-1))

    def forward(self, x):
        """
        x: Tensor of shape [B, 384, 80, 80]
        Returns:
            Khi Train: list chứa 1 tensor [B, 68, 80, 80] (Ghép reg và cls để nạp vào Loss Ultralytics)
            Khi Eval: Tuple (cls_out, reg_out)
        """
        # Branch 1: Classification
        cls_out = self.cv3(x)

        # Branch 2: DFL Regression
        reg_out = self.cv2(x)

        if self.training:
            B = x.shape[0]
            boxes = reg_out.view(B, self.reg_max * 4, -1)
            scores = cls_out.view(B, self.num_classes, -1)
            return {
                "boxes": boxes,
                "scores": scores,
                "feats": [x] # list of feature maps
            }

        return cls_out, reg_out

if __name__ == "__main__":
    # Self-test block to verify dimensions and memory
    print("Testing TrafficLightHead (Head 2)...")
    batch_size = 2
    in_channels = 384
    h, w = 80, 80

    # Mock input from YOLOv12-L C3 layer
    dummy_input = torch.randn(batch_size, in_channels, h, w)
    print(f"Input shape (C3): {dummy_input.shape}")

    model = TrafficLightHead(in_channels=in_channels, num_classes=4)
    cls_out, reg_out = model(dummy_input)

    print(f"Classification Output Shape: {cls_out.shape} -> Expected: [2, 4, 80, 80]")
    print(f"Regression Output Shape: {reg_out.shape} -> Expected: [2, 4, 80, 80]")
    print(f"Total trainable parameters: {sum(p.numel() for p in model.parameters() if p.requires_grad)}")
