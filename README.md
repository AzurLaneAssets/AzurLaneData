# Azur Lane asset pipeline

Automated extraction of Azur Lane art assets to HuggingFace.

- **GitHub**: `AzurLaneAssets/AzurLaneData`
- **HuggingFace dataset**: `w3cww/AzurLaneData`

## Scope

| Category | Source servers | Status |
|---|---|---|
| Ship paintings (whole + fragments reconstructed via mesh UV) | CN | done |
| Chibi / Q-version Spine skeletons, atlases, setup-pose renders | CN | done |
| Dynamic paintings (`spinepainting`) | CN | done |
| Dorm, island, art resources, misc | CN | done |
| UI pages, icon atlases, backgrounds (sliced per sprite) | EN / CN / JP / KR / TW | done |
| Items, chapters, maps, furniture | EN / CN / JP / KR / TW | done |
| Audio (`cue/`) | CN | **not extractable**, see below |

TextAsset, Mesh, materials and shaders are intentionally out of scope.

## Why two tracks

Paintings, chibi skeletons and audio are language-independent, so they are
extracted once from a single server into `shared/`. UI directories contain
baked-in localised text, so each of the five servers is extracted separately
into `ui/<CLIENT>/`.

CN was chosen as the shared source because it is the most complete build.

## Why `azl extract` was replaced

`azlassets` only understands `Texture2D` objects. It skips `UISprite` and any
path containing `char`, exports whole sprite-atlas sheets without slicing them,
and knows nothing about painting fragments. `scripts/export_unity.py` replaces
it and works in four tiers per bundle:

1. **Painting tops** (`painting/`, `paintings/`, `activitypainting/`, ...) —
   decode the texture, then hand it to `azlassets.extractor.restore_painting`,
   which re-assembles the fragments using the `-mesh.obj` UV data.
2. **SpriteAtlas** — walk `m_RenderDataMap`, match `Sprite.m_RenderDataKey`, crop
   each `textureRect` out of the sheet and write one PNG per sprite. Unity uses a
   bottom-left origin, so the crop is `(x, texH - y - h, x + w, texH - y)`.
3. **Plain sprite with its own rect** — crop directly; if the rect covers the
   whole texture, write the texture as-is.
4. **Anything else that carries a texture** — dump it raw.

`scripts/render_spine.js` then renders a setup pose for every chibi skeleton with
`spine-canvas` 3.8.99 + `node-canvas`. `SkeletonRenderer` draws in y-up world
coordinates, so the canvas transform has to be flipped once up front:

```js
ctx.setTransform(1, 0, 0, -1, pad - offset.x, height - pad + offset.y);
```

## Why every run resets the hash state

`azlassets` classifies each bundle as New / Changed / Unchanged / Deleted by
diffing the server `hashes.csv` against the local copy, and **only downloads New
and Changed**. The runner starts without any bundles but restores `hashes*.csv`
from the dataset, so every bundle looks "Unchanged" and the shard quietly
downloads only whatever an old `difflog` happened to list. That is why earlier
runs produced a scattered, partial subset of each directory.

The workflow therefore deletes `hashes*.csv`, `version*.txt` and `difflog/` right
before downloading. Everything is classified New, the shard fetches its complete
whitelist, and the fresh hash list is published back to `state/`.

## Shards

Each job handles one shard so a single runner never has to hold the whole client.

| Shard | Client | Covers |
|---|---|---|
| `shared-painting` | CN | `painting/`, `paintings/`, `*painting/` |
| `shared-char` | CN | `char/`, `dorm3dchar/`, `feastchar/`, `changeskin/`, `spineitem/` |
| `shared-spinepainting` | CN | `spinepainting/` |
| `shared-dorm` | CN | dorm 3D art |
| `shared-island` | CN | `island/` |
| `shared-art` | CN | `artresource/`, `effect/`, `font/` |
| `shared-misc` | CN | remaining shared directories |
| `shared-audio` | CN | `cue/` (see limitation below) |
| `ui-a` `ui-b` `ui-c` | all 5 | the named UI icon/background directories |
| `ui-extra` | all 5 | bare `ui/` — activity page atlases |
| `world-a` `world-b` | all 5 | `item/`, `chapter/`, `map/`, furniture, frames |

## Repository layout on HF

```
shared/
  painting/<bundle>/*.png               reconstructed paintings
  char/<bundle>/spine/*.{skel,atlas,png} + rendered/*.png
  spinepainting/<bundle>/...
  dorm/ island/ art/ misc/
ui/<CLIENT>/
  ui/<page>/*.png                       one folder per UI atlas bundle
  ui/<page>.png                         single-texture bundles
  item/ chapter/ map/ ...
world/<CLIENT>/...
index/<CLIENT>-<shard>.json             per-folder image counts and byte totals
state/<CLIENT>/<shard>/                 hashes.csv / version*.txt / difflog/
```

`publish.py` uploads through `create_commit` in batches and skips anything that
already exists, so a re-run only pushes what actually changed. Binary types that
the HF dataset template does not list in `.gitattributes` (`*.skel`, `*.bundle`,
`*.dat`) are declared by `ensure_lfs_rules()` — without that rule the hub rejects
the push with *"contains binary files, please use xet"*.

## Auditing coverage

```bash
python scripts/verify_coverage.py --client EN      # top-level directories
python tools/audit_ui_pages.py    --client EN      # per-page ui bundles
```

`tools/probe_ui_prefabs.py` samples bundles that are absent from the dataset and
reports their object types. Most bare `ui/*.b` bundles are UI **prefabs**
(GameObject / RectTransform / MonoBehaviour) with no texture inside, so their
absence is not an art gap.

## Known limitation: `cue/` is not a Unity asset

The 2,201 files under `cue/` are not UnityFS bundles. They are **CRI ACB
(Atom Cue Bank)** containers: the file is a single CRI `@UTF` table, with an
embedded `AFS2`/AWB section holding HCA-compressed wave data. UnityPy cannot read
them and no AudioClip exists inside, which is why `shared-audio` exports nothing.

Extracting them needs a CRIWARE toolchain (ACB → AWB → HCA decode, e.g.
vgmstream) plus the HCA key, none of which is wired into the Linux runner yet.
This is tracked as the only remaining gap.

## Setup

`HF_TOKEN` must be configured as a GitHub Actions secret. It is never written
into the repository.

## Legal

Azur Lane assets are copyrighted by Manjuu / Yongshi / Yostar. This pipeline is
for personal, non-commercial archival and research. Do not use the extracted
assets commercially.
