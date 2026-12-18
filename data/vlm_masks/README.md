# Frozen VLM masks

This folder holds the decoded VLM masks used in the paper experiments. They are
the masks for all 175 annotated tiles of the paper corpus and the 18 tiles of the
second benchmark. Each file is a byte-for-byte copy of the archived mask that
the experiments consumed. None of them was generated again for this release.

| Set | Folder | Tiles |
| --- | --- | ---: |
| Paper corpus, training | `paper_corpus/` | 127 |
| Paper corpus, validation | `paper_corpus/` | 14 |
| Paper corpus, frozen benchmark | `paper_corpus/` | 25 |
| Paper corpus, additional New York tiles (not used by the models) | `paper_corpus/` | 9 |
| Second benchmark (benchmark B), nine cities | `benchmark_b/` | 18 |

`manifest.json` lists every mask with its split, city, raster bounds, SHA-256,
pixel counts per class and generation record. `SHA256SUMS` can be checked with
`sha256sum -c SHA256SUMS` from this folder. `python -m voxel_context verify` also
checks every mask. Tile IDs are the original capture IDs used throughout the
repository. The 30 tiles of the released sample are also in `paper_corpus/`, and
their files are identical to `data/assets/<city>/<id>/llm_mask.png`.

## What the masks are

The masks are **model inputs, not labels**. They feed the three VLM channels of
E3 (metal, barren, grass/agriculture). Human reference labels are separate and
are in `data/labeler/` for the released sample.

Each mask is a 2048 × 2048 RGB PNG covering the tile's orthorender. Every pixel
holds one class color from `mask_palette` in the manifest. These are the colors
of `data/classes.json`, IDs 1-7. Background (0) never occurs.

## How they were generated

Each tile's 2048 × 2048 orthorender was sent once to the OpenAI image-edit
endpoint. The request used model `gpt-image-2`, size 1024 × 1024, quality
`medium` and one image per request. The instruction asks for a flat,
fixed-palette class overlay on top of the unchanged image. The manifest contains
both instruction texts:

- `default`: used for 161 masks: 143 corpus tiles and all 18 benchmark B tiles.
- `low_vegetation`: used for 32 corpus tiles. Low vegetation moves from the
  light-green to the dark-green class. These include all Los Angeles,
  Manchester and Rome benchmark tiles and the 9 additional New York tiles.

The generation record of each tile gives the model, size, quality, prompt
variant and prompt SHA-256, the API route and the decoding date. Token usage is
included where the response recorded it: the Batch API requests and benchmark B.
For 26 early corpus masks, the prompt was not stored with the request. They were
made with the tool's default instruction and are marked `"prompt_recorded": false`.

## How they were decoded

The returned 1024 × 1024 image is resized to the orthorender (bicubic) and then
decoded pixel by pixel. Let `s` be the orthorender pixel and `c` the color of a
class. For every `c` and every `alpha` in {0.55, 0.7, 0.85, 1.0}, the expected
color is `alpha * c + (1 - alpha) * s`. The pixel takes the class whose expected
color has the smallest squared RGB distance. No pixel is rejected. Class colors:
red to buildings, dark green to forests, yellow and pink to roads, light green to
grass/agriculture, orange to barren, cyan to water and bright blue to metal. The
exact RGB values are in the manifest under `decoding`.

## Projecting a mask onto a tile

Each voxel column samples one pixel. The column center `(x, y)` maps to
`u = (x - minX) / (maxX - minX)` and `v = (maxY - y) / (maxY - minY)`, clamped
to [0, 1]. Pixel `(round(u * (W - 1)), round(v * (H - 1)))` gives the class, and
every occupied voxel of the column takes it. `raster_bounds_xy` supplies the
bounds. `voxel_context.vlm_masks.project_vlm_mask` implements this rule (it needs
Pillow).

Every mask was projected onto the frozen arrays of its experiment: the E3
training snapshot for training and validation tiles, and the evaluation inputs
for both benchmarks and the additional tiles. All 193 masks reproduce the frozen
`llm_ortho` values on every occupied voxel. `frozen_array_check` in the manifest
records the voxel counts. For the 30 released tiles, the test suite repeats this
check against `data/tiles/<id>.npz`.

## The prompt alone does not reproduce them

`gpt-image-2` is a closed, non-deterministic model. The same request sent again
returns a different mask. In the paper, two draws agree on about 82% of the
pixels, and the metal, barren and grass/agriculture classes agree least.
Reproducing the paper's numbers therefore requires these archived files, not a
new request with the same instruction.

Licensing of these context images is described in [LICENSING.md](../../LICENSING.md).
