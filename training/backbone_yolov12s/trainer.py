"""Ultralytics trainer adapter for HydraNet Head 2."""

from __future__ import annotations

from copy import deepcopy
from pathlib import Path

from torch import nn
from ultralytics.models.yolo.detect.train import DetectionTrainer
from ultralytics.utils import LOGGER

try:
    from .hydranet import BACKBONE_LAYER_COUNT, CLASS_NAMES, MODEL_LAYOUT_VERSION, HydraNet
except ImportError:  # Support ``python train.py`` from this directory.
    from hydranet import BACKBONE_LAYER_COUNT, CLASS_NAMES, MODEL_LAYOUT_VERSION, HydraNet


def _normalise_names(names) -> dict[int, str]:
    if isinstance(names, list):
        return {index: str(name) for index, name in enumerate(names)}
    return {int(index): str(name) for index, name in names.items()}


class HydraNetTrainer(DetectionTrainer):
    """Build HydraNet while retaining Ultralytics data, loss and validation."""

    def get_model(self, cfg=None, weights=None, verbose: bool = True) -> nn.Module:
        if isinstance(weights, HydraNet):
            layout = int(getattr(weights, "model_layout_version", 1))
            if layout != MODEL_LAYOUT_VERSION:
                raise RuntimeError(
                    "This is a legacy HydraNet checkpoint whose backbone was not reliably "
                    "frozen. Start a fresh v2 run from yolo12s.pt instead of resuming it."
                )
            model = deepcopy(weights).float()
            model.criterion = None
            LOGGER.info("HydraNet: restored v2 model for checkpoint resume")
        else:
            source = weights if weights is not None else self.args.pretrained
            if not isinstance(source, (str, Path, nn.Module)):
                raise ValueError("A YOLO12s .pt checkpoint is required as --weights")
            model = HydraNet(backbone_source=source, freeze_backbone=True)

        # BaseTrainer recognizes frozen parameters only when names match
        # model.N.*. These are encoder layers 0..4; Detect is model.5.*.
        self.args.freeze = list(range(BACKBONE_LAYER_COUNT))
        return model

    def set_model_attributes(self) -> None:
        data_names = _normalise_names(self.data["names"])
        if int(self.data["nc"]) != len(CLASS_NAMES) or data_names != CLASS_NAMES:
            raise ValueError(
                "Head 2 dataset must declare exactly four classes: "
                f"{CLASS_NAMES}; received nc={self.data['nc']}, names={data_names}"
            )
        head = self.model.model[-1]
        if int(getattr(head, "nc", -1)) != len(CLASS_NAMES):
            raise ValueError(f"Detect head has nc={getattr(head, 'nc', None)}, expected 4")
        super().set_model_attributes()
