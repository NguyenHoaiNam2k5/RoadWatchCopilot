import torch
from training.backbone_yolov12l.hydranet import HydraNet

print("Initializing HydraNet with real YOLOv12-L backbone...")
model = HydraNet(freeze_backbone=True)
model.eval()

print("Testing forward pass...")
dummy_input = torch.randn(1, 3, 640, 640)
out = model(dummy_input)

print(f"Success! Output type: {type(out)}")
if isinstance(out, tuple):
    print(f"Output shape: {out[0].shape}")
