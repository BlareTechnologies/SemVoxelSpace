import json
import shutil
from pathlib import Path

import numpy as np
import pytest

from voxel_context.data import load_tile
from voxel_context.release import sha256
from voxel_context.vlm_masks import load_vlm_manifest, project_vlm_mask, verify_vlm_masks

ROOT = Path(__file__).resolve().parents[1]


def test_all_frozen_vlm_masks_are_listed_and_match_their_checksums():
    counts = verify_vlm_masks(ROOT)
    assert counts == {"paper_corpus": {"train": 127, "validation": 14, "test": 25, "additional": 9},
                      "benchmark_b": {"test": 18}}


def test_released_sample_masks_are_the_sample_llm_mask_files():
    released = [t for t in load_vlm_manifest(ROOT)["tiles"] if "released_sample" in t]
    assert len(released) == 30
    for record in released:
        assert sha256(ROOT / record["released_sample"]["llm_mask_asset"]) == record["sha256"]


def test_projection_reproduces_the_frozen_llm_ortho_of_the_released_tiles():
    pytest.importorskip("PIL")
    manifest = load_vlm_manifest(ROOT)
    for record in (t for t in manifest["tiles"] if "released_sample" in t):
        tile = load_tile(ROOT / record["released_sample"]["input_path"])
        projected = project_vlm_mask(ROOT / record["path"], record["raster_bounds_xy"], tile["occ"], tile["origin"],
                                     tile["voxel_size"], manifest["mask_palette"])
        occupied = tile["occ"] == 1
        assert np.array_equal(projected[occupied], tile["llm_ortho"][occupied]), record["id"]
        assert not projected[~occupied].any()


def test_unlisted_mask_is_rejected(tmp_path):
    manifest = load_vlm_manifest(ROOT)
    record = manifest["tiles"][0]
    target = tmp_path / record["path"]
    target.parent.mkdir(parents=True)
    shutil.copyfile(ROOT / record["path"], target)
    subset = dict(manifest, tiles=[record], counts={record["set"]: {record["split"]: 1}})
    (tmp_path / "data/vlm_masks/manifest.json").write_text(json.dumps(subset), encoding="utf-8")
    assert verify_vlm_masks(tmp_path) == subset["counts"]
    (target.parent / "extra.png").write_bytes(b"not listed")
    with pytest.raises(ValueError, match="Unlisted"):
        verify_vlm_masks(tmp_path)


def test_changed_mask_is_rejected(tmp_path):
    manifest = load_vlm_manifest(ROOT)
    record = manifest["tiles"][0]
    target = tmp_path / record["path"]
    target.parent.mkdir(parents=True)
    target.write_bytes((ROOT / record["path"]).read_bytes() + b"\0")
    subset = dict(manifest, tiles=[record], counts={record["set"]: {record["split"]: 1}})
    (tmp_path / "data/vlm_masks/manifest.json").write_text(json.dumps(subset), encoding="utf-8")
    with pytest.raises(ValueError, match="checksum"):
        verify_vlm_masks(tmp_path)
