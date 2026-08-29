from ultralytics import YOLO
import torch

model = YOLO("yolo11s.pt")  # or whatever exists
c3_channels = model.model.model[4].cv3.conv.out_channels if hasattr(model.model.model[4], 'cv3') else 128
print("C3 channels:", c3_channels)
