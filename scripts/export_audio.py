"""Export AudioClip objects from AssetBundles to ogg/wav/m4a.

azlassets only exports Texture2D, so this covers the audio gap for the shared
audio shard. Note: cue/ bundles on some servers are encrypted with the "@UTF"
wrapper, which UnityPy cannot read. In that case this script reports the
problem explicitly instead of silently producing nothing.
"""

from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path

from UnityPy import AssetsManager
from UnityPy.enums import ClassIDType


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--source", required=True, help="root of AssetBundles directory")
    p.add_argument("--output", required=True, help="output directory for audio files")
    args = p.parse_args()

    source = Path(args.source)
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)

    magic_count: Counter = Counter()
    total = 0

    bundles = sorted(x for x in source.rglob("*") if x.is_file())
    for bundle in bundles:
        magic_count[bundle.read_bytes()[:4]] += 1

        am = AssetsManager(str(bundle))
        for obj in am.objects:
            if obj.type != ClassIDType.AudioClip:
                continue
            clip = obj.read()
            try:
                samples = clip.samples
            except Exception as exc:  # noqa: BLE001
                print(f"WARN: AudioClip {clip.m_Name!r} failed: {exc}")
                continue
            for filename, data in samples.items():
                target = out_dir / filename
                target.parent.mkdir(parents=True, exist_ok=True)
                if not target.exists():
                    target.write_bytes(data)
                total += 1

    print("bundle magic distribution:", {str(k): v for k, v in magic_count.items()})
    print(f"exported {total} audio files to {out_dir}")

    if total == 0 and any(b"@UTF" in k for k in magic_count):
        print(
            "ERROR: cue bundles are @UTF-encrypted; UnityPy cannot decode them. "
            "A separate uabdec-style decryption step is required."
        )
        raise SystemExit(2)


if __name__ == "__main__":
    main()
