"""Frozen VLM masks of the paper corpus and benchmark B: checksum verification and voxel projection."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from .release import sha256

MANIFEST = Path("data/vlm_masks/manifest.json")
SETS = {"paper_corpus", "benchmark_b"}


def load_vlm_manifest(root: Path) -> dict:
    return json.loads((root / MANIFEST).read_text(encoding="utf-8"))


def verify_vlm_masks(root: Path) -> dict:
    """Check every listed mask against its SHA-256 and refuse unlisted or missing files."""
    root = root.resolve()
    manifest = load_vlm_manifest(root)
    base = (root / MANIFEST).parent
    listed = set()
    for record in manifest["tiles"]:
        if record["set"] not in SETS:
            raise ValueError(f"Unknown VLM mask set: {record['set']}")
        path = (root / record["path"]).resolve()
        if path.parent != base / record["set"] or path.name != f"{record['id']}.png" or path in listed:
            raise ValueError(f"Unsafe or duplicate VLM mask path: {record['path']}")
        listed.add(path)
        if sha256(path) != record["sha256"]:
            raise ValueError(f"VLM mask checksum mismatch: {record['id']}")
    actual = {path.resolve() for path in base.rglob("*.png")}
    if actual != listed:
        raise ValueError("Unlisted or missing VLM mask files")
    counts = {}
    for record in manifest["tiles"]:
        counts.setdefault(record["set"], {}).setdefault(record["split"], 0)
        counts[record["set"]][record["split"]] += 1
    if counts != manifest["counts"]:
        raise ValueError("VLM mask counts do not match the manifest")
    return counts


def project_vlm_mask(mask_path: Path, raster_bounds_xy: dict, occ: np.ndarray, origin: np.ndarray,
                     voxel_size: float, palette: list[dict]) -> np.ndarray:
    """Project a decoded mask onto a Z,Y,X tile grid: one pixel per voxel column, as the paper's datasets were built.

    Returns uint8 class IDs on the occupied voxels and 0 elsewhere. Pillow is required.
    """
    from PIL import Image

    with Image.open(mask_path) as image:
        rgb = np.asarray(image.convert("RGB"), dtype=np.int64)
    height, width = rgb.shape[:2]
    (min_x, min_y), (max_x, max_y) = raster_bounds_xy["min"][:2], raster_bounds_xy["max"][:2]
    span_x, span_y = max(float(max_x) - float(min_x), 1e-6), max(float(max_y) - float(min_y), 1e-6)
    origin = np.asarray(origin, dtype=np.float64).reshape(3)
    voxel_size = float(np.asarray(voxel_size, dtype=np.float64).reshape(-1)[0])
    z, y, x = np.nonzero(occ)
    world_x = origin[0] + (x + 0.5) * voxel_size
    world_y = origin[1] + (y + 0.5) * voxel_size
    u = np.clip((world_x - float(min_x)) / span_x, 0.0, 1.0)
    v = np.clip((float(max_y) - world_y) / span_y, 0.0, 1.0)
    px = np.clip(np.rint(u * (width - 1)).astype(np.int64), 0, width - 1)
    py = np.clip(np.rint(v * (height - 1)).astype(np.int64), 0, height - 1)
    sampled = rgb[py, px]
    keys = (sampled[:, 0] << 16) | (sampled[:, 1] << 8) | sampled[:, 2]
    colors = np.asarray([(int(c["color"][0]) << 16) | (int(c["color"][1]) << 8) | int(c["color"][2]) for c in palette])
    order = np.argsort(colors)
    colors, ids = colors[order], np.asarray([int(c["label"]) for c in palette], dtype=np.uint8)[order]
    position = np.clip(np.searchsorted(colors, keys), 0, len(colors) - 1)
    if np.any(colors[position] != keys):
        raise ValueError(f"{mask_path.name}: sampled colors outside the mask palette")
    labels = np.zeros(occ.shape, dtype=np.uint8)
    labels[z, y, x] = ids[position]
    return labels
