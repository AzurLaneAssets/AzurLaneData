"""Upload only azlassets state files (hashes/version/difflog) to HF.

Excludes AssetBundles/ entirely - those are source data, not state. Uploading
them wastes HF storage and massively slows every run.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path

from huggingface_hub import HfApi


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--repo-id", default="w3cww/AzurLaneData")
    p.add_argument("--client-root", required=True, help="local ClientAssets/<CLIENT> dir")
    p.add_argument("--path-in-repo", required=True)
    p.add_argument("--token", default=os.environ.get("HF_TOKEN"))
    args = p.parse_args()

    if not args.token:
        raise SystemExit("HF_TOKEN not set")

    api = HfApi(token=args.token)
    root = Path(args.client_root)
    if not root.exists():
        print(f"no state dir: {root}")
        return

    files = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(root).as_posix()
        # Only state files; skip the actual bundle payload.
        if rel.startswith("AssetBundles/"):
            continue
        files.append((path, rel))

    if not files:
        print("no state files found")
        return

    print(f"uploading {len(files)} state files")
    for path, rel in files:
        api.upload_file(
            path_or_fileobj=str(path),
            path_in_repo=f"{args.path_in_repo.rstrip('/')}/{rel}",
            repo_id=args.repo_id,
            repo_type="dataset",
            token=args.token,
        )
    print(f"uploaded {len(files)} state files")


if __name__ == "__main__":
    main()
