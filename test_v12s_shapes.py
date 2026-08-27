from ultralytics import YOLO
import torch

try:
    model = YOLO("yolov12s.pt")
    model.model.eval()
    x = torch.randn(1, 3, 640, 640)
    for i, m in enumerate(model.model.model):
        if i > 9: break
        x = m(x)
        if i in [4, 6, 8]:
            print(f"Layer {i} shape: {x.shape}")
except Exception as e:
    print("Error:", e)
