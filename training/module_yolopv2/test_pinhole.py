import pytest
import numpy as np
import sys
import os

# Thêm đường dẫn để import hàm estimate_depth_pinhole từ kaggle_inference.py
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from kaggle_inference import estimate_depth_pinhole

def test_pinhole_geometry_logic():
    """
    Test case 1 (Logic Hình học): Đưa vào 1 bức ảnh tĩnh có 2 chiếc xe.
    - Xe to: Nằm sát mép dưới màn hình (y_max lớn, gần đáy ảnh).
    - Xe nhỏ: Nằm tít ở đường chân trời (y_max nhỏ, gần tâm ảnh c_y).
    """
    img_h = 720
    cam_h = 1.5
    c_y = img_h / 2.0  # 360
    
    # 1. Xe to sát mép dưới (y_max = 700)
    y_max_xe_to = 700.0
    depth_xe_to = estimate_depth_pinhole(y_max_xe_to, img_h=img_h, cam_h=cam_h)
    
    # 2. Xe nhỏ ở đường chân trời (y_max = 380)
    y_max_xe_nho = 380.0
    depth_xe_nho = estimate_depth_pinhole(y_max_xe_nho, img_h=img_h, cam_h=cam_h)
    
    print(f"\n[Test Case 1 - Geometry Logic]")
    print(f"Xe to (Y_max = {y_max_xe_to}): Depth = {depth_xe_to:.2f}m")
    print(f"Xe nhỏ (Y_max = {y_max_xe_nho}): Depth = {depth_xe_nho:.2f}m")
    
    # Tiêu chí ĐẬU 1:
    # 1. Xe to phải ở gần (~ vài mét).
    # 2. Xe nhỏ phải ở xa (~ vài chục mét).
    # 3. Khoảng cách xe to KHÔNG ĐƯỢC LỚN HƠN xe nhỏ.
    
    assert depth_xe_to < depth_xe_nho, "TRƯỢT: Tính ra khoảng cách xe to lại lớn hơn xe nhỏ!"
    assert 2.0 < depth_xe_to < 10.0, "TRƯỢT: Xe to sát mép dưới màn hình phải ở khoảng cách gần (~5m)"
    assert depth_xe_nho > 20.0, "TRƯỢT: Xe nhỏ ở sát chân trời phải ở khoảng cách xa (>20m)"
    
    print("=> KẾT QUẢ: ĐẬU (PASSED)")

if __name__ == "__main__":
    test_pinhole_geometry_logic()
