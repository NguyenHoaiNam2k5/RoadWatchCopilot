"""HydraNet Head 2: a four-class traffic-light detector on YOLO12s C3.

Only the YOLO12s feature extractor up to C3 is kept. Registering those layers
and the Detect head in one ``ModuleList`` is intentional: Ultralytics freezes
layers by names such as ``model.0.*``. The previous implementation registered
the encoder as ``backbone.*``, so BaseTrainer silently unfroze it.
"""

from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import torch
from torch import nn
from ultralytics.nn.modules.head import Detect


CLASS_NAMES = {0: "red", 1: "yellow", 2: "green", 3: "none"}
C3_LAYER_INDEX = 4
BACKBONE_LAYER_COUNT = C3_LAYER_INDEX + 1
C3_STRIDE = 8.0
MODEL_LAYOUT_VERSION = 2


class HydraNet(nn.Module):
    """Frozen YOLO12s-to-C3 encoder followed by one four-class Detect head."""

    def __init__(
        self,
        backbone_source: str | Path | nn.Module = "yolo12s.pt",
        freeze_backbone: bool = True,
    ) -> None:
        super().__init__()
        source_model = self._resolve_source_model(backbone_source)
        source_layers = self._source_layers(source_model)
        if len(source_layers) < BACKBONE_LAYER_COUNT:
            raise ValueError(
                f"YOLO backbone has {len(source_layers)} layers; "
                f"at least {BACKBONE_LAYER_COUNT} are required"
            )

        encoder = deepcopy(list(source_layers[:BACKBONE_LAYER_COUNT]))
        c3_channels = self._infer_c3_channels(encoder)
        head = Detect(nc=len(CLASS_NAMES), ch=(c3_channels,))

        # Detect.stride is normally populated by DetectionModel.build(). This
        # custom graph has one P3/C3 output, whose stride is exactly 8.
        del head.stride
        head.register_buffer("stride", torch.tensor([C3_STRIDE], dtype=torch.float32))
        head.bias_init()

        # Keep Detect last: v8DetectionLoss reads model.model[-1].
        self.model = nn.ModuleList([*encoder, head])
        self.register_buffer("stride", torch.tensor([C3_STRIDE], dtype=torch.float32))

        self.nc = len(CLASS_NAMES)
        self.names = dict(CLASS_NAMES)
        self.reg_max = head.reg_max
        self.task = "detect"
        self.yaml = {
            "nc": self.nc,
            "names": dict(self.names),
            "backbone": "YOLO12s layers 0..4 (C3)",
            "head": "Ultralytics Detect, one stride-8 scale",
        }
        self.args: Any = SimpleNamespace(box=7.5, cls=0.5, dfl=1.5)
        self.criterion = None
        self.model_layout_version = MODEL_LAYOUT_VERSION
        self.backbone_layer_count = BACKBONE_LAYER_COUNT

        if freeze_backbone:
            self.freeze_backbone()

    @staticmethod
    def _resolve_source_model(source: str | Path | nn.Module) -> nn.Module:
        if isinstance(source, nn.Module):
            return source
        source_path = Path(source).expanduser()
        if not source_path.is_file():
            raise FileNotFoundError(f"YOLO12s weights not found: {source_path}")
        from ultralytics import YOLO

        return YOLO(str(source_path)).model

    @staticmethod
    def _source_layers(source_model: nn.Module):
        layers = getattr(source_model, "model", None)
        if layers is None:
            raise TypeError(
                "backbone_source must be an Ultralytics model with a '.model' layer list"
            )
        return layers

    @staticmethod
    def _infer_c3_channels(layers: list[nn.Module]) -> int:
        # Use a small stride-compatible tensor; channel count is independent of
        # image size. Eval mode avoids updating copied BatchNorm statistics.
        modes = [layer.training for layer in layers]
        for layer in layers:
            layer.eval()
        feature = torch.zeros(1, 3, 64, 64)
        with torch.no_grad():
            for layer in layers:
                feature = layer(feature)
        for layer, mode in zip(layers, modes):
            layer.train(mode)
        return int(feature.shape[1])

    def _feature_layers(self):
        """Return encoder layers, including for legacy v1 pickled checkpoints."""
        legacy = self._modules.get("backbone")
        if legacy is not None:
            return list(legacy)[:BACKBONE_LAYER_COUNT]
        count = int(getattr(self, "backbone_layer_count", BACKBONE_LAYER_COUNT))
        return self.model[:count]

    def _detect_head(self) -> Detect:
        """Return Detect head, including for legacy v1 pickled checkpoints."""
        legacy = self._modules.get("head2")
        if legacy is not None:
            return legacy
        return self.model[-1]

    def freeze_backbone(self) -> None:
        """Freeze every C3 encoder parameter; trainer also enforces this by name."""
        for layer in self._feature_layers():
            layer.eval()
            for parameter in layer.parameters():
                parameter.requires_grad = False

    def loss(self, batch: dict[str, torch.Tensor], preds=None):
        """Compute Ultralytics detection loss."""
        if self.criterion is None:
            from ultralytics.utils.loss import v8DetectionLoss

            self.criterion = v8DetectionLoss(self)
        if preds is None:
            preds = self(batch["img"])
        return self.criterion(preds, batch)

    def forward(self, x, *args, **kwargs):
        if isinstance(x, dict):
            return self.loss(x)

        feature = x
        for layer in self._feature_layers():
            feature = layer(feature)
        return self._detect_head()([feature])


if __name__ == "__main__":
    model = HydraNet()
    model.eval()
    with torch.inference_mode():
        prediction, raw = model(torch.zeros(1, 3, 256, 256))
    print(
        f"HydraNet OK: prediction={tuple(prediction.shape)}, "
        f"raw_scales={len(raw)}, classes={model.nc}"
    )
