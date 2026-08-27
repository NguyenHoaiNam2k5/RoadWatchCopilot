from ultralytics import YOLO
import torch

model = YOLO("yolo12l.pt")
model.model.eval()

x = torch.randn(1, 3, 640, 640)
for i, m in enumerate(model.model.model):
    if i > 8:
        break
    x = m(x)
    print(f"Layer {i}: {x.shape}")
