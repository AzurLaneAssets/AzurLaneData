"""Remove the asset bundles that were mistakenly uploaded into ``state/``.

An early version of the pipeline uploaded the whole ``ClientAssets`` tree as
state, which pushed roughly 22,000 source bundles into the dataset. Only the
small CSVs belong there, so this deletes everything under ``state/`` that lives
in an ``AssetBundles`` path, using batched commits.
"""

from __future__ import annotations

import argparse
import os

from huggingface_hub import CommitOperationDelete, HfApi

BATCH = 500


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo-id", default="w3cww/AzurLaneData")
    parser.add_argument("--token", default=os.environ.get("HF_TOKEN"))
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    token = args.token
    if not token:
        print("HF_TOKEN not set")
        return 1

    api = HfApi(token=token)
    targets = []
    for item in api.list_repo_tree(
        args.repo_id, path_in_repo="state", repo_type="dataset", recursive=True
    ):
        if getattr(item, "size", None) is None:
            continue
        if "/AssetBundles/" in item.path:
            targets.append(item.path)

    print(f"found {len(targets)} bundle files under state/")
    if not targets:
        return 0
    if args.dry_run:
        for path in targets[:10]:
            print("  would delete", path)
        return 0

    deleted = 0
    for start in range(0, len(targets), BATCH):
        chunk = targets[start : start + BATCH]
        try:
            api.create_commit(
                repo_id=args.repo_id,
                repo_type="dataset",
                operations=[CommitOperationDelete(path_in_repo=p) for p in chunk],
                commit_message=f"Remove misplaced bundles from state [{start // BATCH + 1}]",
            )
            deleted += len(chunk)
            print(f"deleted {deleted}/{len(targets)}")
        except Exception as exc:  # noqa: BLE001
            print(f"stopped at {deleted}: {exc}")
            break

    print(f"deleted {deleted} files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
