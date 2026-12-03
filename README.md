# Azur Lane asset pipeline

Automated, incremental extraction of Azur Lane art assets to HuggingFace.

- **GitHub**: `AzurLaneAssets/AzurLaneData`
- **HuggingFace dataset**: `w3cww/AzurLaneData`

## Scope

| Category | Source server | Handle | Status |
|---|---|---|---|
| Ship paintings + expressions | CN | `azl extract` + mesh reconstruction | active |
| UI icons / backgrounds (139 dirs) | EN / CN / JP / KR / TW | `azl extract` | active |
| Audio (BGM / voices) | CN | UnityPy AudioClip | experimental, see below |

TextAsset, Mesh, materials and shaders are intentionally out of scope.

## Why two tracks

Ship paintings and audio are language-independent, so they are extracted once
from a single source server (CN) into `shared/`. UI directories contain baked-in
localised text, so each of the five servers is extracted separately into
`ui/<CLIENT>/`.

CN was chosen as the shared source because its voice track is a superset:
Japanese for all ships plus Mandarin for Donghuang (DR) ships.

## How incrementality works

`azlassets` compares the server `hashes.csv` against the local copy and only
downloads files classified as New or Changed. Those small CSV/JSON state files
are persisted to HF under `state/<CLIENT>/<shard>/` and restored at the start of
each run. Without this, every run would re-download the full client.

The pipeline runs on a daily schedule (UTC 16:00 = Beijing 00:00) and can also
be triggered manually with `workflow_dispatch`:

- `full` — all shards
- `shared` — paintings + audio only
- `ui` — UI only

## Shards

Each job handles one shard to stay within the runner's disk limit:

- `shared-painting` — painting, paintings, paintingface, activitypainting, etc.
- `shared-audio` — cue
- `ui-a`, `ui-b`, `ui-c` — the 139 UI directories split into three groups

## Repository layout on HF

```
shared/
  painting/**                  reconstructed paintings
  audio/**                     ogg / wav / m4a
ui/
  EN/**  CN/**  JP/**  KR/**  TW/**
index/
  <CLIENT>/<shard>.json        file list with size + sha256
state/
  <CLIENT>/<shard>/            hashes.csv / version*.txt / difflog/
```

## Known limitation: encrypted audio

The `cue/` bundles on CN are wrapped in `@UTF` encryption and cannot be read
directly by UnityPy. `scripts/export_audio.py` detects this and exits with a
non-zero code; the audio shard therefore fails loudly rather than silently
uploading nothing. Decrypting requires a `uabdec`-style tool (e.g.
`ALBundleCrypt`), which is not yet integrated into the Linux runner.

Image bundles are plain `UnityFS` and are unaffected.

## Setup

The `HF_TOKEN` variable must be configured as a GitHub Actions secret. It is
never written into the repository.

## Legal

Azur Lane assets are copyrighted by Manjuu / Yongshi / Yostar. This pipeline is
for personal, non-commercial archival and research. Do not use the extracted
assets commercially.
