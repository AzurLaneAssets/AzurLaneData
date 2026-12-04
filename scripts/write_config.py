"""Generate config/userconfig.toml for one shard of one client."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import tomli_w

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from shards import ALL_SHARDS


def find_shard(name: str, client: str) -> dict:
    """Locate the shard definition, optionally disambiguated by client."""
    matches = [s for s in ALL_SHARDS if s["shard"] == name]
    if client:
        matches = [s for s in matches if s["client"] == client.upper()]
    if not matches:
        raise SystemExit(f"unknown shard: {name} / {client}")
    return matches[0]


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
    parser = argparse.ArgumentParser()
    parser.add_argument("--shard", required=True)
    parser.add_argument("--client", default="")
    parser.add_argument("--output", default="config/userconfig.toml")
    args = parser.parse_args()

    shard = find_shard(args.shard, args.client)
    target = Path(args.output)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(tomli_w.dumps(build_config(shard["dirs"])).encode("utf-8"))
    print(
        f"wrote {target} with {len(shard['dirs'])} path prefixes "
        f"for {shard['client']}/{shard['shard']}"
    )


if __name__ == "__main__":
    main()
