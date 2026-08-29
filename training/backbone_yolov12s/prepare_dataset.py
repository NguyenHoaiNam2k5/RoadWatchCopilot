"""Build a deterministic, sanitized 20% Head 2 dataset.

Images are linked from BDD100K while cleaned YOLO labels are copied. Sampling
happens only after empty/invalid annotations are removed and is stratified by
the set of classes present in each image.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import shutil
import tempfile
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path


CLASS_NAMES = {0: "red", 1: "yellow", 2: "green", 3: "none"}
IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png"}
SPLITS = ("train", "val")
MARKER_FILE = ".head2_subset.json"
MODULE_DIR = Path(__file__).resolve().parent
REPO_ROOT = MODULE_DIR.parents[1]
DEFAULT_IMAGES_ROOT = REPO_ROOT / "data/raw/bdd100k_images_100k"
DEFAULT_LABELS_ROOT = REPO_ROOT / "data/RoadWatch_Dataset/labels_traffic_lights"
DEFAULT_OUTPUT_ROOT = REPO_ROOT / "data/RoadWatch_Dataset/head2_traffic_lights_20pct"


@dataclass(frozen=True)
class Sample:
    split: str
    stem: str
    image: Path
    label: Path
    clean_rows: tuple[str, ...]
    classes: tuple[int, ...]
    class_counts: tuple[tuple[int, int], ...]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--images-root", type=Path, default=DEFAULT_IMAGES_ROOT)
    parser.add_argument("--labels-root", type=Path, default=DEFAULT_LABELS_ROOT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT_ROOT)
    parser.add_argument("--fraction", type=float, default=0.20)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--force", action="store_true")
    return parser.parse_args()


def image_split_dir(root: Path, split: str) -> Path:
    nested = root / "images" / split
    return nested if nested.is_dir() else root / split


def format_coord(value: float) -> str:
    text = f"{value:.9f}".rstrip("0").rstrip(".")
    return text if text else "0"


def sanitize_label(path: Path, audit: Counter) -> tuple[tuple[str, ...], Counter]:
    rows: list[str] = []
    class_counts: Counter = Counter()
    text = path.read_text(encoding="utf-8")
    nonblank = 0
    for line_number, raw_line in enumerate(text.splitlines(), start=1):
        fields = raw_line.split()
        if not fields:
            continue
        nonblank += 1
        if len(fields) != 5:
            audit["invalid_field_count"] += 1
            continue
        try:
            values = [float(field) for field in fields]
        except ValueError:
            audit["invalid_non_numeric"] += 1
            continue
        if not all(math.isfinite(value) for value in values):
            audit["invalid_non_finite"] += 1
            continue

        class_value, x, y, width, height = values
        class_id = int(class_value)
        if class_value != class_id or class_id not in CLASS_NAMES:
            audit["invalid_class"] += 1
            continue
        if not (0.0 <= x <= 1.0 and 0.0 <= y <= 1.0):
            audit["invalid_center"] += 1
            continue
        if not (0.0 < width <= 1.0 and 0.0 < height <= 1.0):
            audit["invalid_size"] += 1
            continue

        # Clip tiny rounding overflow at image boundaries, and sanitize any
        # legitimate object truncated by the frame edge.
        x1, y1 = max(0.0, x - width / 2), max(0.0, y - height / 2)
        x2, y2 = min(1.0, x + width / 2), min(1.0, y + height / 2)
        clipped_width, clipped_height = x2 - x1, y2 - y1
        if clipped_width <= 0.0 or clipped_height <= 0.0:
            audit["invalid_after_clip"] += 1
            continue
        clipped_x, clipped_y = (x1 + x2) / 2, (y1 + y2) / 2
        if any(
            abs(before - after) > 1e-12
            for before, after in zip(
                (x, y, width, height),
                (clipped_x, clipped_y, clipped_width, clipped_height),
            )
        ):
            audit["boundary_clipped"] += 1

        rows.append(
            " ".join(
                [str(class_id)]
                + [
                    format_coord(value)
                    for value in (clipped_x, clipped_y, clipped_width, clipped_height)
                ]
            )
        )
        class_counts[class_id] += 1

    if nonblank == 0:
        audit["empty_label_files"] += 1
    elif not rows:
        audit["all_invalid_label_files"] += 1
    return tuple(rows), class_counts


def scan_split(images_root: Path, labels_root: Path, split: str) -> tuple[list[Sample], dict]:
    image_dir = image_split_dir(images_root, split)
    label_dir = labels_root / split
    if not image_dir.is_dir():
        raise FileNotFoundError(f"Image split not found: {image_dir}")
    if not label_dir.is_dir():
        raise FileNotFoundError(f"Label split not found: {label_dir}")

    image_by_stem: dict[str, Path] = {}
    for path in sorted(image_dir.iterdir()):
        if path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES:
            if path.stem in image_by_stem:
                raise ValueError(f"Duplicate image stem in {image_dir}: {path.stem}")
            image_by_stem[path.stem] = path.resolve()

    audit: Counter = Counter()
    samples: list[Sample] = []
    label_files = sorted(label_dir.glob("*.txt"))
    for label_path in label_files:
        image_path = image_by_stem.get(label_path.stem)
        if image_path is None:
            audit["labels_without_image"] += 1
            continue
        rows, class_counts = sanitize_label(label_path, audit)
        if not rows:
            continue
        samples.append(
            Sample(
                split=split,
                stem=label_path.stem,
                image=image_path,
                label=label_path.resolve(),
                clean_rows=rows,
                classes=tuple(sorted(class_counts)),
                class_counts=tuple(sorted(class_counts.items())),
            )
        )

    label_stems = {path.stem for path in label_files}
    audit["images_without_label"] = len(set(image_by_stem) - label_stems)
    audit["total_images"] = len(image_by_stem)
    audit["total_label_files"] = len(label_files)
    audit["eligible_images"] = len(samples)
    audit["eligible_boxes"] = sum(len(sample.clean_rows) for sample in samples)
    for sample in samples:
        for class_id, count in sample.class_counts:
            audit[f"eligible_boxes_class_{class_id}"] += count
            audit[f"eligible_images_class_{class_id}"] += 1
    return samples, dict(sorted(audit.items()))


def stable_score(seed: int, split: str, stem: str) -> bytes:
    return hashlib.sha256(f"{seed}:{split}:{stem}".encode()).digest()


def stratified_sample(samples: list[Sample], fraction: float, seed: int) -> list[Sample]:
    target = round(len(samples) * fraction)
    groups: dict[tuple[int, ...], list[Sample]] = defaultdict(list)
    for sample in samples:
        groups[sample.classes].append(sample)

    quotas: dict[tuple[int, ...], int] = {}
    remainders: list[tuple[float, tuple[int, ...]]] = []
    for signature, group in groups.items():
        exact = len(group) * fraction
        quotas[signature] = math.floor(exact)
        remainders.append((exact - quotas[signature], signature))
    remaining = target - sum(quotas.values())
    for _, signature in sorted(remainders, key=lambda item: (-item[0], item[1]))[:remaining]:
        quotas[signature] += 1

    selected: list[Sample] = []
    for signature, group in sorted(groups.items()):
        ordered = sorted(group, key=lambda item: stable_score(seed, item.split, item.stem))
        selected.extend(ordered[: quotas[signature]])
    selected.sort(key=lambda item: item.stem)
    if len(selected) != target:
        raise AssertionError(f"Sampling produced {len(selected)} items, expected {target}")
    return selected


def selection_stats(selected: list[Sample]) -> dict:
    boxes: Counter = Counter()
    images: Counter = Counter()
    signatures: Counter = Counter()
    for sample in selected:
        signatures["/".join(map(str, sample.classes))] += 1
        for class_id, count in sample.class_counts:
            boxes[str(class_id)] += count
            images[str(class_id)] += 1
    missing = sorted(set(map(str, CLASS_NAMES)) - set(boxes))
    if missing:
        raise RuntimeError(f"Selected subset lost required classes: {missing}")
    return {
        "images": len(selected),
        "boxes": sum(boxes.values()),
        "boxes_by_class": dict(sorted(boxes.items())),
        "images_by_class": dict(sorted(images.items())),
        "class_presence_signatures": dict(sorted(signatures.items())),
    }


def validate_output(root: Path, expected: dict[str, int]) -> None:
    stems_by_split: dict[str, set[str]] = {}
    for split in SPLITS:
        images = [path for path in (root / "images" / split).iterdir() if path.is_symlink()]
        labels = list((root / "labels" / split).glob("*.txt"))
        image_stems, label_stems = {path.stem for path in images}, {path.stem for path in labels}
        if len(images) != expected[split] or len(labels) != expected[split]:
            raise RuntimeError(
                f"Output {split} count mismatch: images={len(images)}, labels={len(labels)}, "
                f"expected={expected[split]}"
            )
        if image_stems != label_stems:
            raise RuntimeError(f"Output image/label stems do not match for {split}")
        if any(not path.resolve().is_file() for path in images):
            raise RuntimeError(f"Broken image symlink found in {split}")
        if any(not path.read_text(encoding="utf-8").strip() for path in labels):
            raise RuntimeError(f"Empty sanitized label found in {split}")
        stems_by_split[split] = image_stems
    overlap = stems_by_split["train"] & stems_by_split["val"]
    if overlap:
        raise RuntimeError(f"Train/val leakage: {len(overlap)} duplicate stems")


def write_output(
    root: Path,
    final_root: Path,
    selected_by_split: dict[str, list[Sample]],
    report: dict,
) -> None:
    for split in SPLITS:
        (root / "images" / split).mkdir(parents=True)
        (root / "labels" / split).mkdir(parents=True)

    with (root / "manifest.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["split", "stem", "source_image", "source_label", "classes", "boxes"])
        for split in SPLITS:
            for sample in selected_by_split[split]:
                target_image = root / "images" / split / sample.image.name
                relative_source = os.path.relpath(sample.image, start=target_image.parent)
                target_image.symlink_to(relative_source)
                target_label = root / "labels" / split / f"{sample.stem}.txt"
                target_label.write_text("\n".join(sample.clean_rows) + "\n", encoding="utf-8")
                writer.writerow(
                    [
                        split,
                        sample.stem,
                        str(sample.image),
                        str(sample.label),
                        "/".join(map(str, sample.classes)),
                        len(sample.clean_rows),
                    ]
                )

    yaml_text = (
        f"path: {final_root.resolve()}\n"
        "train: images/train\n"
        "val: images/val\n\n"
        "names:\n"
        "  0: red\n"
        "  1: yellow\n"
        "  2: green\n"
        "  3: none\n"
    )
    (root / "dataset.yaml").write_text(yaml_text, encoding="utf-8")
    (root / "dataset_stats.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    (root / MARKER_FILE).write_text(
        json.dumps({"schema": 1, "purpose": "HydraNet Head 2 generated subset"}) + "\n",
        encoding="utf-8",
    )


def ensure_safe_paths(images_root: Path, labels_root: Path, output: Path) -> None:
    for source in (images_root, labels_root):
        if output == source or output.is_relative_to(source) or source.is_relative_to(output):
            raise ValueError(f"Unsafe output/source overlap: output={output}, source={source}")


def main() -> None:
    args = parse_args()
    if not 0.0 < args.fraction <= 1.0:
        raise ValueError("--fraction must be in (0, 1]")
    images_root = args.images_root.expanduser().resolve()
    labels_root = args.labels_root.expanduser().resolve()
    output = args.output.expanduser().resolve()
    ensure_safe_paths(images_root, labels_root, output)

    if output.exists():
        if not args.force:
            raise FileExistsError(f"Output already exists; pass --force to rebuild: {output}")
        if not (output / MARKER_FILE).is_file():
            raise RuntimeError(
                f"Refusing to replace unrecognized directory without {MARKER_FILE}: {output}"
            )

    selected_by_split: dict[str, list[Sample]] = {}
    report = {
        "fraction": args.fraction,
        "seed": args.seed,
        "images_root": str(images_root),
        "labels_root": str(labels_root),
        "output": str(output),
        "classes": {str(key): value for key, value in CLASS_NAMES.items()},
        "splits": {},
    }
    for split in SPLITS:
        eligible, audit = scan_split(images_root, labels_root, split)
        selected = stratified_sample(eligible, args.fraction, args.seed)
        selected_by_split[split] = selected
        report["splits"][split] = {
            "source_audit": audit,
            "selected": selection_stats(selected),
        }

    output.parent.mkdir(parents=True, exist_ok=True)
    temp = Path(tempfile.mkdtemp(prefix=f".{output.name}.tmp-", dir=output.parent))
    try:
        write_output(temp, output, selected_by_split, report)
        validate_output(temp, {split: len(selected_by_split[split]) for split in SPLITS})
        if output.exists():
            shutil.rmtree(output)
        temp.replace(output)
    except Exception:
        shutil.rmtree(temp, ignore_errors=True)
        raise

    print(json.dumps(report, indent=2, ensure_ascii=False))
    print(f"Dataset YAML: {output / 'dataset.yaml'}")


if __name__ == "__main__":
    main()
