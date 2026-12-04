"""Build a compact JSON index over an exported asset tree.

Hashing every file in a shard that can hold a hundred thousand PNGs is far too
slow, so the index stores per-directory aggregates instead. Individual file
listings are served by the HuggingFace tree API.
"""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp"}
DATA_SUFFIXES = {".skel", ".atlas", ".json", ".csv", ".txt"}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--client", required=True)
    parser.add_argument("--shard", required=True)
    parser.add_argument("--server-version", default="")
    args = parser.parse_args()

    source = Path(args.source)
    folders: dict[str, dict[str, int]] = defaultdict(
        lambda: {"images": 0, "other": 0, "bytes": 0}
    )
    total_images = 0
    total_other = 0
    total_bytes = 0

    if source.exists():
        for path in source.rglob("*"):
            if not path.is_file():
                continue
            rel = path.relative_to(source)
            folder = rel.parent.as_posix() or "."
            size = path.stat().st_size
            bucket = folders[folder]
            bucket["bytes"] += size
            total_bytes += size
            if path.suffix.lower() in IMAGE_SUFFIXES:
                bucket["images"] += 1
                total_images += 1
            else:
                bucket["other"] += 1
                total_other += 1

    index = {
        "client": args.client,
        "shard": args.shard,
        "server_version": args.server_version,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "totals": {
            "images": total_images,
            "other": total_other,
            "bytes": total_bytes,
            "folders": len(folders),
        },
        "folders": {
            name: value
            for name, value in sorted(folders.items())
            if value["images"] or value["other"]
        },
    }

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        f"indexed {total_images} images and {total_other} data files "
        f"across {len(folders)} folders -> {output}"
    )


if __name__ == "__main__":
    main()
