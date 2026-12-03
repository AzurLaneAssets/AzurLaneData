"""Restore azlassets state (hashes/version/difflog) from HuggingFace.

Without this, every CI run starts from scratch and downloads everything.
Only small state files are restored; AssetBundles are never pulled back.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path

from huggingface_hub import HfApi, hf_hub_download


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--repo-id", default="w3cww/AzurLaneData")
    p.add_argument("--client", required=True)
    p.add_argument("--shard", required=True)
    p.add_argument("--target", required=True, help="local ClientAssets/<CLIENT> dir")
    p.add_argument("--token", default=os.environ.get("HF_TOKEN"))
    args = p.parse_args()

    if not args.token:
        raise SystemExit("HF_TOKEN not set")

    api = HfApi(token=args.token)
    prefix = f"state/{args.client}/{args.shard}"

    try:
        files = api.list_repo_files(args.repo_id, repo_type="dataset")
    except Exception as exc:  # noqa: BLE001
        print(f"WARN: cannot list state files: {exc}")
        return

    state_files = [
        f for f in files
        if f.startswith(prefix + "/") and "/AssetBundles/" not in f
    ]
    if not state_files:
        print("no prior state found; this run will be a full download")
        return

    target = Path(args.target)
    for remote in state_files:
        rel = remote[len(prefix) + 1 :]
        local = target / rel
        local.parent.mkdir(parents=True, exist_ok=True)
        cached = hf_hub_download(
            repo_id=args.repo_id,
            filename=remote,
            repo_type="dataset",
            token=args.token,
        )
        local.write_bytes(Path(cached).read_bytes())
        print(f"restored {rel}")
    print(f"restored {len(state_files)} state files")


if __name__ == "__main__":
    main()
