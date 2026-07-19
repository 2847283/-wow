#!/usr/bin/env python3
"""Repack 16 transparent character poses into the Fire Champion 4x4 cell contract."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image


SHEET_SIZE = 1024
GRID_SIZE = 4
CELL_SIZE = SHEET_SIZE // GRID_SIZE
ANCHOR_X = 128
ANCHOR_Y = 232
CELL_MARGIN = 6
ALPHA_THRESHOLD = 8
COMPONENT_COUNT = GRID_SIZE * GRID_SIZE


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    return parser.parse_args()


def load_components(image: Image.Image) -> list[dict[str, object]]:
    rgba = np.asarray(image.convert("RGBA"))
    alpha = rgba[:, :, 3]
    count, labels, stats, centroids = cv2.connectedComponentsWithStats(
        (alpha > ALPHA_THRESHOLD).astype(np.uint8),
        connectivity=8,
    )
    ranked = sorted(
        range(1, count),
        key=lambda index: int(stats[index, cv2.CC_STAT_AREA]),
        reverse=True,
    )[:COMPONENT_COUNT]
    if len(ranked) != COMPONENT_COUNT:
        raise RuntimeError(f"expected 16 character components, found {len(ranked)}")

    components: list[dict[str, object]] = []
    for index in ranked:
        x = int(stats[index, cv2.CC_STAT_LEFT])
        y = int(stats[index, cv2.CC_STAT_TOP])
        width = int(stats[index, cv2.CC_STAT_WIDTH])
        height = int(stats[index, cv2.CC_STAT_HEIGHT])
        area = int(stats[index, cv2.CC_STAT_AREA])
        components.append(
            {
                "index": index,
                "bbox": (x, y, x + width, y + height),
                "area": area,
                "centroid": (float(centroids[index][0]), float(centroids[index][1])),
            }
        )

    ordered: list[dict[str, object]] = []
    by_y = sorted(components, key=lambda component: component["centroid"][1])
    for row in range(GRID_SIZE):
        row_components = by_y[row * GRID_SIZE : (row + 1) * GRID_SIZE]
        ordered.extend(sorted(row_components, key=lambda component: component["centroid"][0]))
    return ordered


def component_crop(image: Image.Image, component: dict[str, object]) -> tuple[Image.Image, float, float, dict[str, int]]:
    x0, y0, x1, y1 = component["bbox"]
    padding = 3
    x0 = max(0, x0 - padding)
    y0 = max(0, y0 - padding)
    x1 = min(image.width, x1 + padding)
    y1 = min(image.height, y1 + padding)
    crop = image.crop((x0, y0, x1, y1)).convert("RGBA")
    alpha = np.asarray(crop.getchannel("A"))
    ys, xs = np.where(alpha > ALPHA_THRESHOLD)
    if xs.size == 0:
        raise RuntimeError("character component became empty after crop")

    max_y = int(ys.max())
    foot_band = max(6, int(round((max_y - int(ys.min()) + 1) * 0.04)))
    foot_xs = xs[ys >= max_y - foot_band + 1]
    foot_x = float(np.median(foot_xs))
    foot_y = float(max_y)
    extents = {
        "left": int(round(foot_x - xs.min())),
        "right": int(round(xs.max() - foot_x)),
        "up": int(round(foot_y - ys.min())),
    }
    return crop, foot_x, foot_y, extents


def fit_scale(prepared: list[tuple[Image.Image, float, float, dict[str, int]]]) -> float:
    scale = 1.2
    for crop, _, _, extents in prepared:
        scale = min(scale, (CELL_SIZE - CELL_MARGIN * 2) / float(crop.width))
        if extents["up"] > 0:
            scale = min(scale, (ANCHOR_Y - CELL_MARGIN) / float(extents["up"]))
    if scale <= 0.0:
        raise RuntimeError("could not find a positive common character scale")
    return scale


def repack(input_path: Path, output_path: Path) -> dict[str, object]:
    image = Image.open(input_path).convert("RGBA")
    components = load_components(image)
    prepared = [component_crop(image, component) for component in components]
    scale = fit_scale(prepared)
    output = Image.new("RGBA", (SHEET_SIZE, SHEET_SIZE), (0, 0, 0, 0))
    frame_reports: list[dict[str, object]] = []

    for frame_index, (crop, foot_x, foot_y, _) in enumerate(prepared):
        width = max(1, int(round(crop.width * scale)))
        height = max(1, int(round(crop.height * scale)))
        resized = crop.resize((width, height), Image.Resampling.LANCZOS)
        cell_left = frame_index % GRID_SIZE * CELL_SIZE
        desired_x = cell_left + int(round(ANCHOR_X - foot_x * scale))
        minimum_x = cell_left + CELL_MARGIN
        maximum_x = cell_left + CELL_SIZE - CELL_MARGIN - width
        destination_x = min(max(desired_x, minimum_x), maximum_x)
        destination_y = frame_index // GRID_SIZE * CELL_SIZE + int(round(ANCHOR_Y - foot_y * scale))
        output.alpha_composite(resized, (destination_x, destination_y))
        actual_anchor_x = destination_x - cell_left + foot_x * scale
        actual_anchor_y = destination_y - frame_index // GRID_SIZE * CELL_SIZE + foot_y * scale
        frame_reports.append(
            {
                "row": frame_index // GRID_SIZE,
                "column": frame_index % GRID_SIZE,
                "destination": [destination_x, destination_y],
                "size": [width, height],
                "actual_anchor": [round(actual_anchor_x, 2), round(actual_anchor_y, 2)],
                "anchor_delta": [round(actual_anchor_x - ANCHOR_X, 2), round(actual_anchor_y - ANCHOR_Y, 2)],
            }
        )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    temporary = output_path.with_name(output_path.stem + ".tmp.png")
    output.save(temporary, format="PNG", optimize=True)
    temporary.replace(output_path)
    return {
        "input": str(input_path),
        "output": str(output_path),
        "source_size": [image.width, image.height],
        "output_size": [SHEET_SIZE, SHEET_SIZE],
        "components": len(components),
        "common_scale": round(scale, 6),
        "frames": frame_reports,
    }


def main() -> None:
    args = parse_args()
    print(json.dumps(repack(args.input, args.output), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
