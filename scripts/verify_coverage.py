"""Audit HuggingFace coverage against the live game manifest.

Pulls the CDN ``hashes.csv`` for every version type, builds the full set of
top-level directories, then compares it with what the dataset actually holds.
"""

from __future__ import annotations

import argparse
import os
import urllib.parse
import urllib.request
from collections import defaultdict

from huggingface_hub import HfApi

from azlassets import config, protobuf
from azlassets.classes import Client

HF_CLIENT_DIRS = {"ui", "world", "shared"}


def fetch_manifest(client_name: str):
    """Return ``{top_dir: bundle_count}`` across every version type."""
    client_config = config.load_client_config(Client[client_name])
    response = protobuf.get_version_response(client_config.gateip, client_config.gateport)

    tops: dict[str, int] = defaultdict(int)
    for version in response.pb.version:
        if not version.startswith("$"):
            continue
        url = f"{client_config.cdnurl}/android/hash/" + urllib.parse.quote(version, safe="$")
        request = urllib.request.Request(url, headers={"User-Agent": "AzurLaneDataBot"})
        try:
            text = urllib.request.urlopen(request, timeout=120).read().decode("utf-8", "replace")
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
    parser.add_argument("--repo-id", default="w3cww/AzurLaneData")
    parser.add_argument("--client", default="EN")
    parser.add_argument("--token", default=os.environ.get("HF_TOKEN"))
    args = parser.parse_args()

    api = HfApi(token=args.token)
    remote = set()
    for root in ("ui", "world", "shared"):
        try:
            for item in api.list_repo_tree(
                args.repo_id, path_in_repo=root, repo_type="dataset", recursive=True
            ):
                if getattr(item, "size", None) is None:
                    continue
                parts = item.path.split("/")
                if len(parts) > 2:
                    # shared/<group>/<dir>/..., ui/<client>/<dir>/...
                    remote.add(parts[2])
        except Exception:
            continue

    manifest = fetch_manifest(args.client)
    total = sum(manifest.values())
    print(f"{args.client} 服清单：{len(manifest)} 个顶层目录 / {total} 个 bundle")

    missing = sorted(
        (name for name in manifest if name not in remote and name != "(root)"),
        key=lambda n: -manifest[n],
    )
    covered = len(manifest) - len(missing)
    print(f"HF 已覆盖目录：{covered}/{len(manifest)}")
    if missing:
        print(f"\n仍缺 {len(missing)} 个目录：")
        for name in missing:
            print(f"  {name:38s} {manifest[name]:6d} bundles")
    else:
        print("全部目录均已覆盖")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
