import os
from pathlib import Path
import unittest

import torch
import yaml

from training.backbone_yolov12s.hydranet import (
    BACKBONE_LAYER_COUNT,
    CLASS_NAMES,
    HydraNet,
)


ROOT = Path(__file__).resolve().parents[3]
WEIGHTS = Path(os.environ.get("YOLO12S_WEIGHTS", ROOT / "yolo12s.pt"))


class Head2PipelineTests(unittest.TestCase):
    def test_dataset_yaml_has_four_classes(self):
        config = yaml.safe_load(
            (ROOT / "training/backbone_yolov12s/dataset_head2.yaml").read_text(
                encoding="utf-8"
            )
        )
        self.assertEqual(config["names"], CLASS_NAMES)
        self.assertEqual(config["train"], "images/train")
        self.assertEqual(config["val"], "images/val")

    def test_only_detect_head_receives_gradients(self):
        if not WEIGHTS.is_file():
            raise FileNotFoundError(WEIGHTS)
        model = HydraNet(WEIGHTS)
        model.train()
        model.freeze_backbone()

        batch = {
            "img": torch.rand(2, 3, 128, 128),
            "batch_idx": torch.tensor([0, 1]),
            "cls": torch.tensor([[0.0], [1.0]]),
            "bboxes": torch.tensor([[0.5, 0.5, 0.1, 0.1], [0.4, 0.4, 0.1, 0.1]]),
        }
        loss, _ = model(batch)
        loss.sum().backward()

        encoder_parameters = [
            parameter
            for layer in model.model[:BACKBONE_LAYER_COUNT]
            for parameter in layer.parameters()
        ]
        head_parameters = list(model.model[-1].parameters())
        self.assertTrue(all(not parameter.requires_grad for parameter in encoder_parameters))
        self.assertTrue(all(parameter.grad is None for parameter in encoder_parameters))
        self.assertTrue(any(parameter.grad is not None for parameter in head_parameters))
        self.assertEqual(model.model[-1].nc, 4)

    def test_inference_output_has_four_class_scores(self):
        model = HydraNet(WEIGHTS).eval()
        with torch.inference_mode():
            prediction, raw = model(torch.zeros(1, 3, 128, 128))
        self.assertEqual(prediction.shape[1], 4 + len(CLASS_NAMES))
        self.assertEqual(raw["scores"].shape[1], len(CLASS_NAMES))


if __name__ == "__main__":
    unittest.main()
