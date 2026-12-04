"""Upload a shard's output to the HuggingFace dataset repo.

Layout in repo w3cww/AzurLaneData:
  shared/painting/**     - reconstructed ship paintings (CN source)
  shared/audio/**        - BGM / voice audio (CN source)
  ui/<CLIENT>/<shard>/** - localised UI images per server
  index/<CLIENT>/<shard>.json
  state/<CLIENT>/<shard>/ - hashes/version/difflog for incremental runs
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path

from huggingface_hub import HfApi


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--repo-id", default="w3cww/AzurLaneData")
    p.add_argument("--source", required=True, help="local directory to upload")
    p.add_argument("--path-in-repo", required=True)
    p.add_argument("--token", default=os.environ.get("HF_TOKEN"))
    args = p.parse_args()

    if not args.token:
        raise SystemExit("HF_TOKEN not set")

    api = HfApi(token=args.token or None)
    api.create_repo(args.repo_id, repo_type="dataset", exist_ok=True)

    source = Path(args.source)
    if not source.exists():
        print(f"nothing to upload: {source} does not exist")
        return

    file_count = sum(1 for x in source.rglob("*") if x.is_file())
    if file_count == 0:
        print(f"nothing to upload: {source} is empty")
        return

    print(f"uploading {file_count} files from {source} -> {args.path_in_repo}")
    api.upload_folder(
        folder_path=str(source),
        path_in_repo=args.path_in_repo.rstrip("/"),
        repo_id=args.repo_id,
        repo_type="dataset",
        token=args.token or None,
    )
    print(f"uploaded {file_count} files to {args.path_in_repo}")


if __name__ == "__main__":
    main()
