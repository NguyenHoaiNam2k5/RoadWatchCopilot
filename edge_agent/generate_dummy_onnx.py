import torch
import torch.nn as nn
import os

class DummyDetector(nn.Module):
    def forward(self, x):
        # x is [1, 3, 640, 640]
        # output is [1, 5, 8400]
        out = torch.zeros((1, 5, 8400), dtype=torch.float32)
        # Create one confident fake bounding box for 'speed_sign'
        # [cx, cy, w, h] in normalized coordinates or original? YOLOv8 uses original scale
        out[0, 0, 0] = 320.0 # cx
        out[0, 1, 0] = 320.0 # cy
        out[0, 2, 0] = 100.0 # w
        out[0, 3, 0] = 100.0 # h
        out[0, 4, 0] = 0.95  # confidence for class 0
        return out

class DummyClassifier(nn.Module):
    def forward(self, x):
        # x is [1, 3, 64, 64]
        # output is [1, 13] for digits 0-11 and unknown
        out = torch.zeros((1, 13), dtype=torch.float32)
        out[0, 5] = 0.99 # Predict class 5 (which is '50')
        return out

if __name__ == "__main__":
    os.makedirs("/home/t9/code/P-162/edge_agent/models", exist_ok=True)
    
    detector = DummyDetector()
    classifier = DummyClassifier()
    
    dummy_input_det = torch.randn(1, 3, 640, 640)
    torch.onnx.export(
        detector, 
        dummy_input_det, 
        "/home/t9/code/P-162/edge_agent/models/roadwatch_detector_v2.onnx",
        input_names=['images'],
        output_names=['output0'],
        opset_version=14
    )
    
    dummy_input_cls = torch.randn(1, 3, 64, 64)
    torch.onnx.export(
        classifier, 
        dummy_input_cls, 
        "/home/t9/code/P-162/edge_agent/models/roadwatch_speed_digits_v2.onnx",
        input_names=['images'],
        output_names=['output0'],
        opset_version=14
    )
    print("Dummy ONNX models generated.")
