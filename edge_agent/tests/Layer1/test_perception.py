import pytest
import numpy as np
from src.Layer1.perception import extract_lanes_from_mask, estimate_depth_pinhole
from src.contracts import Lanes

def test_estimate_depth_pinhole():
    # Test 1: Bounding box touches bottom of the image
    depth = estimate_depth_pinhole(y_max=720, img_h=720, cam_h=1.5)
    assert depth > 0
    assert depth < 5.0 # Should be very close to the camera

    # Test 2: Bounding box touches exactly the center horizon
    depth = estimate_depth_pinhole(y_max=360, img_h=720, cam_h=1.5)
    assert depth == 100.0 # Upper half is capped at 100m in our logic

    # Test 3: Normal case (e.g., a car in front)
    depth1 = estimate_depth_pinhole(y_max=500, img_h=720, cam_h=1.5)
    depth2 = estimate_depth_pinhole(y_max=600, img_h=720, cam_h=1.5)
    assert depth1 > depth2 # Object higher up in image should be further away

def test_extract_lanes_from_mask():
    # Create a dummy mask 100x100
    mask = np.zeros((100, 100), dtype=np.uint8)
    
    # Left lane: a vertical line at x=20
    mask[:, 20] = 1
    
    # Right lane: a vertical line at x=80
    mask[:, 80] = 1
    
    lanes = extract_lanes_from_mask(mask, sample_step=10)
    
    assert isinstance(lanes, Lanes)
    assert len(lanes.left_lane) > 0
    assert len(lanes.right_lane) > 0
    
    # Check if x coordinates are roughly correct
    # The extraction returns [x_avg, y]
    assert lanes.left_lane[0][0] == 20
    assert lanes.right_lane[0][0] == 80
