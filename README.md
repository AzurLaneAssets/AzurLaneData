# Azur Lane asset pipeline

Automated extraction and cataloguing of Azur Lane art assets on HuggingFace.

- **GitHub**: `AzurLaneAssets/AzurLaneData`
- **HuggingFace dataset**: `w3cww/AzurLaneData` — start at the
  [dataset card](https://huggingface.co/datasets/w3cww/AzurLaneData) or the
  [classified index](https://huggingface.co/datasets/w3cww/AzurLaneData/blob/main/index/README.md).

## Scope

| Category | Source servers | Status |
|---|---|---|
| Ship paintings (whole + fragments reconstructed via mesh UV) | CN | done |
| Chibi / Q-version Spine skeletons, atlases, setup-pose renders | CN | done |
| Dynamic paintings (`spinepainting`, Live2D) | CN | done |
| Dorm, island, art resources, misc | CN | done |
| UI pages, icon atlases, backgrounds (sliced per sprite) | EN / CN / JP / KR / TW | done |
| Items, chapters, maps, furniture | EN / CN / JP / KR / TW | done |
| Audio (`cue/`, CRI ACB → Ogg Vorbis) | CN | done |

TextAsset, Mesh, materials and shaders are intentionally out of scope.

## Why two tracks

Paintings, chibi skeletons and audio are language-independent, so they are
extracted once from a single server into `shared/`. UI directories contain
baked-in localised text, so each of the five servers is extracted separately
into `ui/<CLIENT>/` and `world/<CLIENT>/`.

CN was chosen as the shared source because it is the most complete build.

## Classification and index

The catalogue follows standard digital-asset-management practice: a small
**controlled vocabulary**, one **declared home** per asset, and independent
**facets** for everything else. Files are never moved to satisfy a query.

| Facet | Values | Purpose |
|---|---|---|
| `content_type` | 12 (painting, chibi, dynamic, portrait, icon, ui, background, scene, furniture, island, audio, other) | what the asset is; mutually exclusive |
| `subject` | 12 (ship, equipment, commander, furniture, dorm, island, story, event, map, battle, system, other) | what the asset is about; orthogonal |
| `source` | shared / EN / CN / JP / KR / TW | which client build it came from |
| `derivation` | source / sliced / reconstructed / rendered / decoded | raw texture or a derivative produced here |
| `declared` | yes / fallback | whether a directory has a reviewed canonical name |

Vocabulary lives in `taxonomy.py` — adding a term is an explicit edit, never a
free-form value supplied at publish time. Unrecognised directories are reported
with `declared: "fallback"` instead of being silently mislabelled.

Generated outputs on HF:

```
index/README.md                  human entry point: tables per content type
index/catalog.json               vocabulary + library-wide statistics
index/by-category/<id>.json      one queryable file per content type
index/<CLIENT>-<SHARD>.json      classified shard index + compact folder detail
README.md                        dataset card
```

## Entity indexes

For people who want to look things up by **game object** rather than by asset
folder, `scripts/build_entity_indexes.py` publishes the same style of JSON as
[Fernando2603/AzurLane](https://github.com/Fernando2603/AzurLane) under
`entity/` on HF. Every asset URL points back into this dataset, and ship,
equipment, skill and meowfficer records carry names in all five client
languages.

| File | Contents |
|---|---|
| `ship_names.json` | ship group ID → EN / CN / JP / KR / TW names |
| `equipment.json`, `equipment_icon.json`, `equipment_skill.json` | equipment metadata, icon links, skills |
| `skill.json`, `skill_icon.json` | skills and icon links |
| `ship_skin.json`, `ship_skin_list.json`, `skin.json`, `skin_list.json` | ships → skins, paintings, chibi portraits |
| `meowfficer*.json` | Meowfficers and their talents |
| `bgm.json`, `bgm_link.json` | BGM metadata and direct audio links |
| `voiceline.json`, `voicelink.json` | per-skin voice lines with text and audio links |

```python
import requests
base = "https://huggingface.co/datasets/w3cww/AzurLaneData/resolve/main/entity/"
ships = requests.get(base + "ship_names.json").json()
print(ships["20101"])  # {'EN': 'Amazon', 'CN': '女将', ...}
```

The English metadata baseline comes from the public Fernando2603 JSON files;
names and IDs come from `AzurLaneTools/AzurLaneLuaScripts` config tables for all
five servers. Regenerate with:

```bash
python scripts/fetch_configs.py --out config_cache
python scripts/build_entity_indexes.py --out entity_out --publish
```

Rebuild and publish the catalogue after shard indexes change:

```bash
python scripts/build_catalog.py --index-dir <dir-with-shard-indexes> \
  --out catalog_out --publish --token "$HF_TOKEN"
```

It accepts both the current `azurlane.shard-index/2` files and the legacy flat
ones, upgrading the latter in place. Nothing is re-downloaded.

## Verifying what is published

Sampling hides failures, so nothing here is sampled. `tools/check_links.py`
collects every URL in every entity JSON, batches them through the Hub's
`get_paths_info` (which only returns paths that exist) and reports per-field
coverage plus every genuinely broken link:

```bash
HF_TOKEN=... python tools/check_links.py --dir entity
# 19,323 unique paths to verify -> 19,323 confirmed -> broken links total: 0
```

The coverage column in `entity/README.md` is computed by the generator from the
artefacts it just wrote, not typed by hand, so the numbers cannot drift away
from the files. The entity workflow runs the same script in CI and refuses to
publish a build that fails it.

Both catalogue and entity workflows run on a schedule and on demand, so the
indexes are rebuilt by CI rather than by a laptop:

| Workflow | Trigger | Produces |
|---|---|---|
| `entity.yml` (`entity-indexes`) | daily 18:00 CST, manual | `entity/*.json` on HF and in this repo |
| `catalog.yml` (`catalogue`) | after any pipeline run, daily 12:00 UTC | `index/**`, dataset card |
| `pipeline.yml` | manual, per shard | assets under `shared/`, `ui/`, `world/` |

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

Rendering is only enabled for `shared-char`; dynamic paintings were too heavy
for a single runner and their skeletons had a high failure rate, so only their
skeleton/atlas/original sheets are shipped.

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
| `shared-gallery` | CN | manga / story art not reached by the whitelist |
| `shared-misc` | CN | remaining shared directories |
| `shared-audio` | CN | `cue/` |
| `ui-a` `ui-b` `ui-c` | all 5 | the named UI icon/background directories |
| `ui-extra` | all 5 | bare `ui/` — activity page atlases |
| `world-a` `world-b` | all 5 | `item/`, `chapter/`, `map/`, furniture, frames |

## Directory layout on HF

```
shared/
  painting/<bundle>/*.png               reconstructed paintings
  char/<bundle>/spine/*.{skel,atlas,png} + rendered/*.png
  spinepainting/<bundle>/...
  dorm/ island/ art/ misc/ gallery/ audio/
ui/<CLIENT>/
  ui/<page>/*.png                       one folder per UI atlas bundle
  item/ chapter/ map/ ...
world/<CLIENT>/...
index/                                  classified catalogue (see above)
state/<CLIENT>/<shard>/                 hashes.csv / version*.txt / difflog/
```

`publish.py` uploads through `create_commit` in batches and skips anything that
already exists, so a re-run only pushes what actually changed. Binary types that
the HF dataset template does not list in `.gitattributes` (`*.skel`, `*.bundle`,
`*.dat`) are declared by `ensure_lfs_rules()` — without that rule the hub rejects
the push with *"contains binary files, please use xet"*.

## Audio

`cue/*.b` files are not UnityFS bundles. They are **CRI ACB (Atom Cue Bank)**
containers: one CRI `@UTF` table with an embedded `AFS2`/AWB section holding
HCA-compressed wave data. UnityPy finds no AudioClip in them, which is why the
old `azl extract` path exported nothing.

`scripts/export_audio.py` uses vgmstream to enumerate and decode the streams,
then ffmpeg to transcode them to Ogg Vorbis. vgmstream detects the container by
file extension, so each `.b` bundle is aliased to a temporary `.acb` symlink
before probing.

## Auditing coverage

```bash
python scripts/verify_coverage.py --client EN      # top-level directories
python tools/audit_ui_pages.py    --client EN      # per-page ui bundles
python tools/shard_coverage.py    --client EN      # unclaimed directories
```

`tools/probe_ui_prefabs.py` samples bundles that are absent from the dataset and
reports their object types. Most bare `ui/*.b` bundles are UI **prefabs**
(GameObject / RectTransform / MonoBehaviour) with no texture inside, so their
absence is not an art gap.

## What the CI commits

Only two of the four workflows write to this repository, and both write to
`entity/`; everything else lands on the Hub.

| Workflow | Schedule (CST) | Commits here |
|---|---|---|
| `pipeline` | 00:00 | no — assets and shard indexes go to HF |
| `catalogue` | 20:00, plus after every `pipeline` run | no — catalogue JSON goes to HF |
| `entity-indexes` | 18:10 | `entity/*.json` — only when the game configs changed |
| `heartbeat` | 11:23 | `.github/heartbeat.md` — only when `main` is 20 days stale |

Activity matters because **GitHub disables all `schedule:` triggers in a public
repository after 60 days with no commit**, and workflow runs do not count as
activity. Since `entity-indexes` only commits when Manjuu ships new content, a
quiet stretch of the calendar could otherwise stop the nightly runs silently.
`heartbeat.yml` checks the age of the newest commit on `main` every day and
writes `.github/heartbeat.md` once it passes 20 days, which resets the timer
with 40 days of slack. It carries no dataset content.

If a schedule ever does get disabled, re-enable it with:

```bash
gh workflow enable --repo AzurLaneAssets/AzurLaneData pipeline
gh workflow enable --repo AzurLaneAssets/AzurLaneData catalogue
gh workflow enable --repo AzurLaneAssets/AzurLaneData entity-indexes
gh workflow enable --repo AzurLaneAssets/AzurLaneData heartbeat
```

The Hub has no equivalent inactivity rule, so the dataset itself is unaffected
either way.

## Setup

`HF_TOKEN` must be configured as a GitHub Actions secret. It is never written
into the repository.

## Legal

Azur Lane assets are copyrighted by Manjuu / Yongshi / Yostar. This pipeline is
for personal, non-commercial archival and research. Do not use the extracted
assets commercially.
