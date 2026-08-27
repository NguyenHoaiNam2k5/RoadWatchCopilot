# HydraNet Head 2 — traffic lights

This directory is the single source of truth for preparing, training, testing,
and running the four-class traffic-light head (`red`, `yellow`, `green`,
`none`). The obsolete one-class Kaggle pipeline has been removed.

## 1. Prepare the deterministic 20% subset

From the repository root:

```bash
python3 -m training.backbone_yolov12s.prepare_dataset
```

Defaults are exactly:

```text
images: data/raw/bdd100k_images_100k
labels: data/RoadWatch_Dataset/labels_traffic_lights
output: data/RoadWatch_Dataset/head2_traffic_lights_20pct
fraction: 0.20
seed: 42
```

The script removes empty labels, removes invalid bbox rows, clips tiny boundary
rounding overflow, and then samples by class-presence strata. It links images,
copies sanitized labels, and emits `dataset.yaml`, `dataset_stats.json`, and
`manifest.csv`. Rebuild only with `--force`; the script refuses to replace a
directory it did not create.

Expected selected image counts from the current dataset:

```text
train: 7,856 / 39,278 eligible
val:   1,131 /  5,653 eligible
```

## 2. Verify the model and freeze boundary

```bash
python3 -m unittest discover -s training/backbone_yolov12s/tests -v
```

If the base checkpoint is outside the repository, set
`YOLO12S_WEIGHTS=/path/to/yolov12s.pt` for this command.

YOLO12s layers 0–4 produce C3 (`256` channels, stride `8`) and are frozen.
Only `model.5.*`, the four-class Detect head, is optimized. The trainer asserts
that dataset metadata and the Detect head both have the exact four classes.

## 3. Train

One GPU (AutoBatch targets 90% VRAM):

```bash
python3 -m training.backbone_yolov12s.train --device 0
```

Two GPUs, only when `nvidia-smi -L` really lists both devices:

```bash
python3 -m training.backbone_yolov12s.train --device 0,1 --batch 32 --workers 4
```

`batch` is global under DDP and must be divisible by the GPU count. Workers are
per rank. FP16, channels-last, cosine LR, class weighting, restrained HSV/scale
augmentation, and one checkpoint per epoch are configured for T4 training.

Resume a Spot-instance checkpoint:

```bash
python3 -m training.backbone_yolov12s.train \
  --resume training/backbone_yolov12s/runs/hydranet_head2_4class_v2/weights/last.pt
```

Legacy checkpoints are intentionally rejected for resume because their
backbones were silently unfrozen and their dataset metadata declared one class.

## AWS paths used for this run

The inspected `g4dn.2xlarge` has **one Tesla T4**, 8 vCPU, and 30 GiB RAM—not
two T4s. Prepare the subset on AWS instead of uploading local symlinks:

```bash
/home/ubuntu/yolo_env/bin/python \
  /home/ubuntu/P-162/training/backbone_yolov12s/prepare_dataset.py \
  --images-root /home/ubuntu/dataset/bdd100k_images_100k \
  --labels-root /home/ubuntu/dataset/labels_traffic_lights \
  --output /home/ubuntu/dataset/head2_traffic_lights_20pct
```

Then train from `/home/ubuntu/P-162` with the generated AWS YAML and
`/home/ubuntu/yolov12s.pt`.

For the reusable subset restored at the standard NVMe location, use
`dataset_head2_aws.yaml`. Persist the archive in S3 under
`s3://roadwatch-dataset-p162/head2_traffic_lights_20pct_v2/` together with its
SHA-256 checksum and `dataset_stats.json`.
