"""Publish an already-built entity index directory to the dataset.

Kept separate from generation so CI can verify the artefacts first and only
upload once every link resolves.

    HF_TOKEN=... python scripts/publish_entity.py --dir entity_out
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

REPO = "w3cww/AzurLaneData"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dir", default="entity_out")
    parser.add_argument("--token", default="")
    parser.add_argument("--message", default="Publish entity-keyed JSON indexes")
    args = parser.parse_args()

    from huggingface_hub import CommitOperationAdd, HfApi

    source = Path(args.dir)
    files = sorted(source.glob("*.json"))
    if not files:
        print(f"nothing to publish in {source}")
        return 2
    readme = source / "README.md"
    if readme.is_file():
        files.append(readme)

    api = HfApi(token=args.token or None)
    operations = [
        CommitOperationAdd(path_or_fileobj=str(path), path_in_repo=f"entity/{path.name}")
        for path in files
    ]
    try:
        api.create_commit(
            repo_id=REPO,
            repo_type="dataset",
            operations=operations,
            commit_message=args.message,
        )
    except Exception as exc:  # noqa: BLE001
        # A daily rebuild with no upstream change produces an empty diff, which
        # the Hub rejects. That is a success, not a failure.
        if "no files" in str(exc).lower() or "identical" in str(exc).lower():
            print("nothing changed, dataset already up to date")
            return 0
        raise
    print(f"published {len(operations)} files to entity/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
