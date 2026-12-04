"""Build a classified index over one exported shard.

The old index dumped every bundle folder as a flat dictionary. That is a
directory listing, not an index: a reader cannot tell what any of it is. This
version applies the controlled vocabulary in ``taxonomy.py`` and produces two
layers:

* ``collections`` -- one row per game-side top-level directory, with canonical
  Chinese/English names, content type, subject, source and example paths;
* ``folders`` -- the compact machine-readable detail, stored as arrays.

Metadata follows the usual DAM split: descriptive (what it is), structural
(path / parent collection) and administrative (source client, game version,
generation time).
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from taxonomy import CATEGORIES, SUBJECTS, classify  # noqa: E402

IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp"}
DATA_SUFFIXES = {".skel", ".atlas", ".json", ".csv", ".txt", ".ogg"}
FOLDER_COLUMNS = ["images", "data_files", "bytes"]

# Derivation is a facet about how the file came to exist. It is inferred from
# the source directory, never taken from a free-form tag.
DERIVATION_BY_DIRECTORY = {
    "painting": "reconstructed",
    "paintings": "reconstructed",
    "paintingsother": "reconstructed",
    "activitypainting": "reconstructed",
    "buildpainting": "reconstructed",
    "guildpainting": "reconstructed",
    "metapainting": "reconstructed",
    "shoppainting": "reconstructed",
    "feastpainting": "reconstructed",
    "commanderpainting": "reconstructed",
    "char": "rendered",
    "dorm3dchar": "rendered",
    "feastchar": "rendered",
    "changeskin": "rendered",
    "cue": "decoded",
}


def derivation_for(top: str, folder_names: list[str]) -> str:
    if top in DERIVATION_BY_DIRECTORY:
        return DERIVATION_BY_DIRECTORY[top]
    if any("/spine" in f or "/atlas" in f for f in folder_names):
        return "sliced"
    return "source"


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
        lambda: {"images": 0, "data_files": 0, "bytes": 0}
    )
    by_top: dict[str, set[str]] = defaultdict(set)

    if source.exists():
        for path in source.rglob("*"):
            if not path.is_file():
                continue
            rel = path.relative_to(source)
            folder = rel.parent.as_posix() or "."
            size = path.stat().st_size
            bucket = folders[folder]
            bucket["bytes"] += size
            if path.suffix.lower() in IMAGE_SUFFIXES:
                bucket["images"] += 1
            else:
                bucket["data_files"] += 1
            by_top[folder.split("/")[0]].add(folder)

    totals = {"images": 0, "data_files": 0, "bytes": 0}
    for value in folders.values():
        for key in totals:
            totals[key] += value[key]

    collections = []
    for top, folder_set in sorted(by_top.items()):
        facets = classify(top)
        folder_names = sorted(folder_set)
        examples = [f if f == top else f[len(top) + 1 :] for f in folder_names[:3]]
        collections.append(
            {
                **facets,
                "derivation": derivation_for(top, folder_names),
                "images": sum(folders[f]["images"] for f in folder_names),
                "data_files": sum(folders[f]["data_files"] for f in folder_names),
                "bytes": sum(folders[f]["bytes"] for f in folder_names),
                "bundles": len(folder_names),
                "example_folders": examples,
            }
        )
    collections.sort(key=lambda x: (-x["images"], -x["bytes"], x["directory"]))

    content_types = sorted({c["content_type"] for c in collections})
    subjects = sorted({c["subject"] for c in collections})

    index = {
        "schema": "azurlane.shard-index/2",
        "description": "分片索引：collections 是分类后的资源组，folders 是紧凑的明细数组",
        "client": args.client,
        "shard": args.shard,
        "server_version": args.server_version,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "facets": {
            "content_type": [c for c in CATEGORIES if c["id"] in content_types],
            "subject": [s for s in SUBJECTS if s["id"] in subjects],
            "source": args.client,
        },
        "summary": {"collections": len(collections), "bundles": len(folders), **totals},
        "collections": collections,
        "folder_columns": FOLDER_COLUMNS,
        "folders": {
            name: [folders[name]["images"], folders[name]["data_files"], folders[name]["bytes"]]
            for name in sorted(folders)
        },
    }

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        f"indexed {totals['images']} images and {totals['data_files']} data files "
        f"in {len(collections)} collections / {len(folders)} folders -> {output}"
    )


if __name__ == "__main__":
    main()
