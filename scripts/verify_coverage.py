"""Audit dataset coverage against the live game manifest.

Compares the top-level directories advertised by the CDN ``hashes*.csv`` files
with the directories that actually exist in the dataset. Listing only one level
deep keeps the audit fast even though the dataset holds 200k+ files.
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

SHARED_GROUPS = [
    "painting",
    "char",
    "spinepainting",
    "dorm",
    "island",
    "art",
    "misc",
    "audio",
]


def fetch_manifest(client_name: str) -> dict[str, int]:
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


def children(api: HfApi, repo_id: str, path: str) -> set[str]:
    """Return the immediate directory names under ``path``."""
    names: set[str] = set()
    try:
        for item in api.list_repo_tree(repo_id, path_in_repo=path, repo_type="dataset"):
            if item.__class__.__name__ == "RepoFolder":
                names.add(item.path.split("/")[-1])
    except Exception:
        pass
    return names


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo-id", default="w3cww/AzurLaneData")
    parser.add_argument("--client", default="EN")
    parser.add_argument("--token", default=os.environ.get("HF_TOKEN"))
    args = parser.parse_args()

    api = HfApi(token=args.token or None)

    shared: set[str] = set()
    for group in SHARED_GROUPS:
        shared |= children(api, args.repo_id, f"shared/{group}")

    per_client = children(api, args.repo_id, f"ui/{args.client}") | children(
        api, args.repo_id, f"world/{args.client}"
    )

    manifest = fetch_manifest(args.client)
    total = sum(manifest.values())
    print(f"{args.client}: manifest lists {len(manifest)} top-level directories / {total} bundles")

    missing = sorted(
        (name for name in manifest if name != "(root)" and name not in shared | per_client),
        key=lambda n: -manifest[n],
    )
    if not missing:
        print("all top-level directories are covered")
        return 0

    print(f"\nstill missing {len(missing)} directories / {sum(manifest[n] for n in missing)} bundles:")
    for name in missing:
        print(f"  {name:38s} {manifest[name]:6d} bundles")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
