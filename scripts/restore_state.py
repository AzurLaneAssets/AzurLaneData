"""Restore azlassets state (version/hashes/difflog) from HuggingFace.

Without this every CI run re-downloads a shard from scratch. Only the small
state files are restored; ``AssetBundles`` is never pulled back.

The directory is listed with ``list_repo_tree`` rather than ``list_repo_files``
because the dataset now holds hundreds of thousands of objects and enumerating
the whole repository just to find four CSVs is prohibitively slow.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path

from huggingface_hub import HfApi, hf_hub_download


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo-id", default="w3cww/AzurLaneData")
    parser.add_argument("--client", required=True)
    parser.add_argument("--shard", required=True)
    parser.add_argument("--target", required=True, help="ClientAssets/<CLIENT> directory")
    parser.add_argument("--token", default=os.environ.get("HF_TOKEN"))
    args = parser.parse_args()

    token = args.token
    if not token:
        raise SystemExit("HF_TOKEN not set")

    api = HfApi(token=token)
    prefix = f"state/{args.client}/{args.shard}"

    try:
        entries = api.list_repo_tree(
            args.repo_id,
            path_in_repo=prefix,
            repo_type="dataset",
            recursive=True,
        )
        remote_files = [
            item.path for item in entries if getattr(item, "size", None) is not None
        ]
    except Exception as exc:  # noqa: BLE001
        print(f"WARN: cannot list state files: {exc}")
        return

    remote_files = [f for f in remote_files if "/AssetBundles/" not in f]
    if not remote_files:
        print("no prior state found; this run starts from scratch")
        return

    target = Path(args.target)
    for remote in remote_files:
        relative = remote[len(prefix) + 1 :]
        local = target / relative
        local.parent.mkdir(parents=True, exist_ok=True)
        try:
            cached = hf_hub_download(
                repo_id=args.repo_id,
                filename=remote,
                repo_type="dataset",
                token=token,
            )
            local.write_bytes(Path(cached).read_bytes())
        except Exception as exc:  # noqa: BLE001
            print(f"WARN: failed to restore {relative}: {exc}")
    print(f"restored {len(remote_files)} state files")


if __name__ == "__main__":
    main()
