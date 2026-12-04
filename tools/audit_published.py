"""End-to-end audit of everything we publish.

Treats the dataset as a stranger would: download each JSON, walk every field,
count blanks, sample HTTP-verify the URLs, and flag mojibake. Prints one table
of findings with a severity so the fixes can be prioritised.

    HF_TOKEN=... python tools/audit_published.py [--samples 6] [--json out.json]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

REPO = "w3cww/AzurLaneData"
BASE = f"https://huggingface.co/datasets/{REPO}/resolve/main/"
ENTITY_FILES = [
    "bgm", "bgm_link", "equipment", "equipment_icon", "equipment_skill",
    "meowfficer", "meowfficer_list", "meowfficer_talent", "meowfficer_talent_list",
    "ship_names", "ship_skin", "ship_skin_list", "skill", "skill_icon",
    "skin", "skin_list", "voiceline", "voicelink",
]

# Fields whose value must be an absolute URL pointing at our own dataset.
URL_FIELDS = {
    "link", "icon", "image", "banner", "chibi", "painting", "painting_n",
    "qicon", "shipyard", "background", "background2", "bgm", "preview",
}

# Characters that show up when UTF-8 was decoded as Shift-JIS/cp932 and then
# re-encoded. Half-width katakana and the "unknown" block are dead giveaways.
MOJIBAKE = re.compile(r"[\uff61-\uff9f]|[\u3013\u3014]|[\u7e3a-\u7e5f]{2,}")


def fetch(name: str) -> dict:
    url = f"{BASE}entity/{name}.json"
    req = urllib.request.Request(url, headers={"User-Agent": "AzurLaneDataAudit/1"})
    with urllib.request.urlopen(req, timeout=180) as response:
        return json.loads(response.read().decode("utf-8"))


def walk(value, path="", out=None):
    """Yield ``(dotted_path, leaf)`` for every scalar, keeping list indices."""
    if out is None:
        out = []
    if isinstance(value, dict):
        for key, child in value.items():
            walk(child, f"{path}.{key}" if path else str(key), out)
    elif isinstance(value, list):
        for index, child in enumerate(value):
            walk(child, f"{path}[]", out)
    else:
        out.append((path, value))
    return out


def is_blank(value) -> bool:
    return value is None or value == "" or value == [] or value == {}


def check_url(url: str) -> tuple[str, int]:
    """Range-request one URL. Returns ``(status, bytes)``; status 'ERR' on reject."""
    try:
        req = urllib.request.Request(
            url, headers={"User-Agent": "AzurLaneDataAudit/1", "Range": "bytes=0-1023"}
        )
        with urllib.request.urlopen(req, timeout=45) as response:
            return "ok", len(response.read())
    except urllib.error.HTTPError as exc:
        return f"HTTP{exc.code}", 0
    except Exception as exc:  # noqa: BLE001
        return type(exc).__name__, 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--samples", type=int, default=8, help="URLs to test per file/field")
    parser.add_argument("--json", default="", help="write the raw report here")
    args = parser.parse_args()

    report: list[dict] = []
    docs: dict[str, dict] = {}

    for name in ENTITY_FILES:
        try:
            docs[name] = fetch(name)
        except Exception as exc:  # noqa: BLE001
            report.append({"file": name, "level": "FATAL", "what": f"unreachable: {type(exc).__name__}"})
            continue

        doc = docs[name]
        leaves = walk(doc)
        blank = Counter()
        mojibake = Counter()
        urls: dict[str, list[str]] = {}

        for path, value in leaves:
            field = path.split(".")[-1].replace("[]", "")
            if is_blank(value):
                blank[field] += 1
            if isinstance(value, str):
                if MOJIBAKE.search(value):
                    mojibake[path.split(".")[-1]] += 1
                if value.startswith("http"):
                    urls.setdefault(field, []).append(value)

        entry_count = len(doc) if isinstance(doc, dict) else len(doc)
        report.append({
            "file": name, "level": "INFO", "what": f"{entry_count} entries, {len(leaves)} leaves",
        })

        # Every URL field: how many entries have it, and do samples resolve?
        for field, found in sorted(urls.items()):
            foreign = [u for u in found if "huggingface.co/datasets/" + REPO not in u]
            if foreign:
                report.append({
                    "file": name, "level": "ERROR",
                    "what": f"{field}: {len(foreign)} URLs point outside our dataset "
                            f"(example: {foreign[0][:90]})",
                })
            sample = found[:: max(1, len(found) // args.samples)][: args.samples]
            with ThreadPoolExecutor(max_workers=8) as pool:
                results = list(pool.map(check_url, sample))
            bad = [(u, s) for (u, _n), s in zip(zip(sample, [0] * len(sample)), results) if s[0] != "ok"]
            bad = [(u, s) for u, s in zip(sample, results) if s[0] != "ok"]
            if bad:
                report.append({
                    "file": name, "level": "ERROR",
                    "what": f"{field}: {len(bad)}/{len(sample)} sampled URLs fail "
                            f"({bad[0][1]}: {bad[0][0][-80:]})",
                })
            else:
                report.append({
                    "file": name, "level": "OK",
                    "what": f"{field}: {len(found)} set, {len(sample)} sampled URLs resolve",
                })

        for field, count in blank.most_common(8):
            if field in ("names",):
                continue
            report.append({
                "file": name, "level": "WARN",
                "what": f"{field}: {count} blank",
            })
        for field, count in mojibake.most_common(5):
            report.append({
                "file": name, "level": "ERROR", "what": f"mojibake in {field}: {count}",
            })

    # Cross-file consistency: every skin id in skin.json should be reachable
    # from ship_skin.json, otherwise one of the two is wrong.
    if "skin" in docs and "ship_skin" in docs:
        skin_ids = set(docs["skin"])
        in_ship = set()
        for ship in docs["ship_skin"].values():
            in_ship.update(str(k) for k in (ship.get("skins") or {}))
        missing = skin_ids - in_ship
        report.append({
            "file": "cross", "level": "WARN" if missing else "OK",
            "what": f"{len(missing)} skin ids absent from ship_skin.skins "
                    f"(e.g. {sorted(missing)[:5]})",
        })

    if "voiceline" in docs and "voicelink" in docs:
        vl = docs["voicelink"]
        empty = [k for k, v in vl.items() if not v]
        report.append({
            "file": "cross", "level": "INFO",
            "what": f"voicelink: {len(empty)}/{len(vl)} skins have zero linked clips",
        })

    # Print grouped by severity so the actionable stuff is on top.
    order = {"FATAL": 0, "ERROR": 1, "WARN": 2, "OK": 3, "INFO": 4}
    current = None
    for row in sorted(report, key=lambda r: (order[r["level"]], r["file"])):
        if row["level"] != current:
            current = row["level"]
            print(f"\n=== {current} ===")
        print(f"  [{row['file']:20s}] {row['what']}")

    counts = Counter(r["level"] for r in report)
    print("\n" + "  ".join(f"{k}={v}" for k, v in sorted(counts.items(), key=lambda x: order[x[0]])))

    if args.json:
        Path(args.json).write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0 if counts["FATAL"] + counts["ERROR"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
