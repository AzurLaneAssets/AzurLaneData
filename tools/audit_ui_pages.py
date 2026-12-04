"""Compare the per-client ``ui/`` page list on the CDN with what the dataset holds.

Every ``ui`` bundle becomes one folder (``ui/<CLIENT>/ui/<bundle name>``), so the
bundle basenames from ``hashes*.csv`` give the authoritative page list for a
client. Anything absent from the dataset is a real coverage gap for that client.
"""

from __future__ import annotations

import argparse
import urllib.parse
import urllib.request
from collections import defaultdict

from azlassets import config, protobuf
from azlassets.classes import Client
from huggingface_hub import HfApi


def manifest_pages(client_name: str) -> dict[str, int]:
    client_config = config.load_client_config(Client[client_name])
    response = protobuf.get_version_response(client_config.gateip, client_config.gateport)
    pages: dict[str, int] = defaultdict(int)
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
            path = line.split(",")[0]
            if not path.startswith("ui/"):
                continue
            name = path.split("/")[1]
            if name.endswith(".b"):
                name = name[:-2]
            pages[name] += 1
    return pages


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--client", default="EN")
    parser.add_argument("--repo-id", default="w3cww/AzurLaneData")
    parser.add_argument("--token", default=None)
    args = parser.parse_args()

    pages = manifest_pages(args.client)
    api = HfApi(token=args.token or None)
    have: set[str] = set()
    try:
        for item in api.list_repo_tree(
            args.repo_id, path_in_repo=f"ui/{args.client}/ui", repo_type="dataset"
        ):
            if item.__class__.__name__ == "RepoFolder":
                have.add(item.path.split("/")[-1])
    except Exception:
        pass

    missing = sorted(set(pages) - have)
    bundles = sum(pages[name] for name in missing)
    print(
        f"[{args.client}] manifest pages={len(pages)} on-hf={len(have)} "
        f"missing={len(missing)} bundles={bundles}"
    )
    for name in missing[:60]:
        print(f"  {name} ({pages[name]} bundles)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
