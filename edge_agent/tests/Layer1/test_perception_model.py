import pytest
import os
import torch
from src.Layer1.perception import PerceptionModel

def test_perception_model_init_missing_weights():
    # It should throw FileNotFoundError if weights don't exist
    with pytest.raises(FileNotFoundError):
        PerceptionModel(weights_path="dummy_nonexistent.pt", device="cpu", yolopv2_dir="src/Layer1/vendor/YOLOPv2")

