from ultralytics import YOLO
import torch

try:
    model = YOLO("yolo12l.pt")
    print("Model loaded.")
    # Find out what C3 (P3) is. Usually it's index 4 or 6 in the backbone.
    for i, m in enumerate(model.model.model):
        print(f"Layer {i}: {m.__class__.__name__}, params: {sum(p.numel() for p in m.parameters())}")
except Exception as e:
    print(f"Error: {e}")
