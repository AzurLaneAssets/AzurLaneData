"""Generate config/userconfig.toml for a specific client and shard."""

from __future__ import annotations

import argparse
import tomli_w
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from shards import ALL_SHARDS


def build_config(whitelist: list[str]) -> dict:
    return {
        "user": {"useragent": "AzurLaneDataBot/1.0"},
        "filepaths": {
            "asset-directory": "ClientAssets",
            "extract-directory": "ClientExtract",
        },
        "download": {"filters": {"whitelist": whitelist, "blacklist": []}},
        "import": {
            "filters": {
                "use-download-filters": True,
                "whitelist": [],
                "blacklist": [],
            }
        },
        "extract": {
            "filters": {
                "use-download-filters": False,
                "whitelist": whitelist,
                "blacklist": [],
            }
        },
        "meta": {"version": 6},
    }


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--shard", required=True, choices=list(ALL_SHARDS))
    p.add_argument("--output", default="config/userconfig.toml")
    args = p.parse_args()

    target = Path(args.output)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(tomli_w.dumps(build_config(ALL_SHARDS[args.shard])).encode("utf-8"))
    print(f"wrote {target} with {len(ALL_SHARDS[args.shard])} paths for shard {args.shard}")


if __name__ == "__main__":
    main()
