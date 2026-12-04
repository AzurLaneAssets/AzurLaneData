"""Sample the ``ui/*.b`` bundles the dataset does not have and report their contents.

Those bundles are only interesting if they carry a Texture2D or a SpriteAtlas.
If they are pure UI prefabs (GameObject / RectTransform / MonoBehaviour) there is
no artwork inside them and the "gap" is a false alarm.
"""

from __future__ import annotations

import collections
import os
import random
import urllib.request
from pathlib import Path

import UnityPy
from huggingface_hub import HfApi

from azlassets import config, protobuf
from azlassets.classes import Client


def manifest(client_name: str) -> dict[str, str]:
    client_config = config.load_client_config(Client[client_name])
    response = protobuf.get_version_response(client_config.gateip, client_config.gateport)
    out: dict[str, str] = {}
    import urllib.parse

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
            parts = line.split(",")
            if len(parts) < 3:
                continue
            path = parts[0]
            if not path.startswith("ui/") or "/" in path[3:]:
                continue  # nested bundles are already handled by the ui-a/b/c shards
            out[path] = parts[2]
    return out


def main() -> int:
    client = "EN"
    cdn = config.load_client_config(Client[client]).cdnurl
    api = HfApi(token=os.environ.get("HF_TOKEN"))
    have = set()
    for item in api.list_repo_tree(
        "w3cww/AzurLaneData", path_in_repo=f"ui/{client}/ui", repo_type="dataset"
    ):
        if item.__class__.__name__ == "RepoFolder":
            have.add(item.path.split("/")[-1])

    entries = manifest(client)
    missing = {p: h for p, h in entries.items() if p.split("/")[1] not in have}
    print(f"missng bare ui bundles: {len(missing)}")

    random.seed(0)
    keys = list(missing)
    sample = random.sample(keys, min(80, len(keys)))
    staging = Path("tmp_probe/sample")
    staging.mkdir(parents=True, exist_ok=True)

    tally = collections.Counter()
    artful = []
    for path in sample:
        filehash = missing[path]
        target = staging / (path.split("/")[1] + ".b")
        if not target.exists():
            request = urllib.request.Request(
                f"{cdn}/android/resource/{filehash}", headers={"User-Agent": "AzurLaneDataBot"}
            )
            try:
                target.write_bytes(urllib.request.urlopen(request, timeout=120).read())
            except Exception:
                tally["download-failed"] += 1
                continue
        try:
            env = UnityPy.load(str(target))
            types = [obj.type.name for obj in env.objects]
        except Exception:
            tally["load-failed"] += 1
            continue
        tally.update(types)
        if "Texture2D" in types or "SpriteAtlas" in types:
            artful.append((path, types))

    print("object types across sample:", dict(tally))
    print(f"bundles carrying art: {len(artful)}")
    for path, types in artful[:15]:
        print("  ", path, types)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
