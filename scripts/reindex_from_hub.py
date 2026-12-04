"""Rebuild one shard index from the files actually present on HuggingFace.

Used when an index was overwritten or a shard published before its index was
final. The file tree on the hub is the source of truth; no asset is downloaded.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from taxonomy import CATEGORIES, SUBJECTS, classify  # noqa: E402

IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp"}
DERIVATION_BY_DIRECTORY = {
    "painting": "reconstructed", "paintings": "reconstructed",
    "paintingsother": "reconstructed", "activitypainting": "reconstructed",
    "buildpainting": "reconstructed", "guildpainting": "reconstructed",
    "metapainting": "reconstructed", "shoppainting": "reconstructed",
    "feastpainting": "reconstructed", "commanderpainting": "reconstructed",
    "char": "rendered", "dorm3dchar": "rendered", "feastchar": "rendered",
    "changeskin": "rendered", "cue": "decoded",
}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", default="w3cww/AzurLaneData")
    parser.add_argument("--prefix", required=True, help="HF 上的资源目录，如 shared/audio")
    parser.add_argument("--client", default="CN")
    parser.add_argument("--shard", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--token", default=os.environ.get("HF_TOKEN", ""))
    parser.add_argument("--publish", action="store_true")
    args = parser.parse_args()

    from huggingface_hub import CommitOperationAdd, HfApi

    api = HfApi(token=args.token or None)
    folders: dict[str, list[int]] = defaultdict(lambda: [0, 0, 0])
    for item in api.list_repo_tree(
        args.repo, path_in_repo=args.prefix, repo_type="dataset", recursive=True
    ):
        size = getattr(item, "size", None)
        if size is None:
            continue
        rel = item.path[len(args.prefix) + 1 :]
        if "/" not in rel:
            continue
        folder = rel.rsplit("/", 1)[0]
        bucket = folders[folder]
        bucket[2] += size
        if Path(rel).suffix.lower() in IMAGE_SUFFIXES:
            bucket[0] += 1
        else:
            bucket[1] += 1

    by_top: dict[str, set[str]] = defaultdict(set)
    for folder in folders:
        by_top[folder.split("/")[0]].add(folder)

    collections = []
    for top, group in by_top.items():
        names = sorted(group)
        facets = classify(top)
        derivation = DERIVATION_BY_DIRECTORY.get(
            top, "sliced" if any("/spine" in f or "/atlas" in f for f in names) else "source"
        )
        collections.append(
            {
                **facets,
                "derivation": derivation,
                "images": sum(folders[f][0] for f in names),
                "data_files": sum(folders[f][1] for f in names),
                "bytes": sum(folders[f][2] for f in names),
                "bundles": len(names),
                "example_folders": [f if f == top else f[len(top) + 1 :] for f in names[:3]],
            }
        )
    collections.sort(key=lambda x: (-x["images"], -x["bytes"], x["directory"]))

    content_types = {c["content_type"] for c in collections}
    subjects = {c["subject"] for c in collections}
    index = {
        "schema": "azurlane.shard-index/2",
        "description": "分片索引：collections 是分类后的资源组，folders 是紧凑的明细数组",
        "client": args.client,
        "shard": args.shard,
        "server_version": "",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "facets": {
            "content_type": [c for c in CATEGORIES if c["id"] in content_types],
            "subject": [s for s in SUBJECTS if s["id"] in subjects],
            "source": "shared" if args.shard.startswith("shared-") else args.client,
        },
        "summary": {
            "collections": len(collections),
            "bundles": len(folders),
            "images": sum(f[0] for f in folders.values()),
            "data_files": sum(f[1] for f in folders.values()),
            "bytes": sum(f[2] for f in folders.values()),
        },
        "collections": collections,
        "folder_columns": ["images", "data_files", "bytes"],
        "folders": {name: value for name, value in sorted(folders.items())},
    }

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"reindexed {len(folders)} folders / {index['summary']['data_files']} data files -> {output}")

    if args.publish:
        target = f"index/{args.client}-{args.shard}.json"
        api.create_commit(
            repo_id=args.repo,
            repo_type="dataset",
            operations=[CommitOperationAdd(path_or_fileobj=str(output), path_in_repo=target)],
            commit_message=f"Rebuild {target} from the published file tree",
        )
        print(f"published {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
