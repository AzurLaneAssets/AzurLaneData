"""Upload only azlassets state files (hashes/version/difflog) to HF.

Excludes AssetBundles/ entirely - those are source data, not state. Uses a
single batch upload to avoid burning the 128 commits/hour HF rate limit.
"""

from __future__ import annotations

import argparse
import os
import shutil
import tempfile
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

    api = HfApi(token=args.token or None)
    root = Path(args.client_root)
    if not root.exists():
        print(f"no state dir: {root}")
        return

    # Stage only state files into a temp dir, then upload once.
    with tempfile.TemporaryDirectory() as tmp:
        stage = Path(tmp)
        count = 0
        for path in sorted(root.rglob("*")):
            if not path.is_file():
                continue
            rel = path.relative_to(root).as_posix()
            if rel.startswith("AssetBundles/"):
                continue
            target = stage / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)
            count += 1

        if count == 0:
            print("no state files found")
            return

        print(f"uploading {count} state files in one batch")
        api.upload_folder(
            folder_path=str(stage),
            path_in_repo=args.path_in_repo.rstrip("/"),
            repo_id=args.repo_id,
            repo_type="dataset",
            token=args.token or None,
        )
    print(f"uploaded {count} state files")


if __name__ == "__main__":
    main()
