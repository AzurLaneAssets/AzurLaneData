"""Emit the GitHub Actions job matrix for a given run mode.

Prints a JSON array of shard entries. ``run_mode`` selects which tag groups
participate, so a patch run never re-downloads the directories that already
went through the first pass.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from shards import ALL_SHARDS

MODES = {
    "core": {"core"},
    "patch": {"patch"},
    "audio": {"audio"},
    "full": {"core", "patch", "audio"},
}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", default="patch", choices=sorted(MODES))
    parser.add_argument("--client", default="", help="限单个服务器，留空为全部")
    parser.add_argument("--shard", default="", help="只跑指定分片，逗号分隔")
    args = parser.parse_args()

    wanted = MODES[args.mode]
    client = args.client.strip().upper()
    only = {s.strip() for s in args.shard.split(",") if s.strip()}

    entries = []
    for shard in ALL_SHARDS:
        if not (set(shard["tags"]) & wanted):
            continue
        if client and shard["client"] != client:
            continue
        if only and shard["shard"] not in only:
            continue
        entries.append(
            {
                "shard": shard["shard"],
                "client": shard["client"],
                "out": shard["out"],
            }
        )

    print(json.dumps(entries, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
