"""Check that every game directory is claimed by at least one shard.

A directory that no shard's whitelist mentions can never be downloaded, no
matter how often the pipeline runs. This runs offline against ``shards.py`` and
the live CDN manifest.
"""

from __future__ import annotations

import argparse
import sys
import urllib.parse
import urllib.request
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from shards import ALL_SHARDS, build_shards  # noqa: E402

from azlassets import config, protobuf  # noqa: E402
from azlassets.classes import Client  # noqa: E402


def fetch_manifest(client_name: str) -> dict[str, int]:
    client_config = config.load_client_config(Client[client_name])
    response = protobuf.get_version_response(client_config.gateip, client_config.gateport)
    tops: dict[str, int] = defaultdict(int)
    for version in response.pb.version:
        if not version.startswith("$"):
            continue
        url = f"{client_config.cdnurl}/android/hash/" + urllib.parse.quote(version, safe="$")
        request = urllib.request.Request(url, headers={"User-Agent": "AzurLaneDataBot"})
        try:
            text = urllib.request.urlopen(request, timeout=180).read().decode("utf-8", "replace")
        except Exception:
            continue
        for line in text.splitlines():
            if not line.strip():
                continue
            path = line.split(",")[0]
            top = path.split("/")[0] if "/" in path else "(root)"
            tops[top] += 1
    return tops


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--client", default="EN")
    args = parser.parse_args()

    build_shards()
    claimed: dict[str, list[str]] = defaultdict(list)
    for shard in ALL_SHARDS:
        for prefix in shard["dirs"]:
            name = prefix.strip("/")
            claimed[name].append(f"{shard['shard']}:{shard['client']}")

    manifest = fetch_manifest(args.client)
    orphans = {name: count for name, count in manifest.items() if name != "(root)" and name not in claimed}

    print(f"{args.client}: {len(manifest)} top-level directories, {len(claimed)} claimed by shards")
    if not orphans:
        print("every directory is covered by at least one shard")
        return 0

    print(f"\nnot claimed by any shard: {len(orphans)} directories / {sum(orphans.values())} bundles")
    for name, count in sorted(orphans.items(), key=lambda kv: -kv[1]):
        print(f"  {name:38s} {count:6d} bundles")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
