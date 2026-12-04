"""Verify every published URL against the Hub, exactly and exhaustively.

Sampling hides failures. This collects every URL in every entity JSON, batches
them through ``get_paths_info`` (which only returns paths that exist) and
reports per-field coverage plus a list of genuinely broken links.

    HF_TOKEN=... python tools/check_links.py [--dir entity] [--json out.json]
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.parse
from collections import Counter, defaultdict
from pathlib import Path

REPO = "w3cww/AzurLaneData"
URL_FIELDS = {
    "link", "icon", "image", "banner", "chibi", "painting", "painting_n",
    "qicon", "shipyard", "background", "background2", "bgm", "preview",
}


def rel_path(url: str) -> str | None:
    marker = f"/datasets/{REPO}/resolve/main/"
    if marker not in url:
        return None
    return urllib.parse.unquote(url.split(marker, 1)[1].split("?")[0])


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dir", default="entity")
    parser.add_argument("--batch", type=int, default=900)
    parser.add_argument("--json", default="")
    args = parser.parse_args()

    from huggingface_hub import HfApi

    api = HfApi()

    docs: dict[str, dict] = {}
    wanted: dict[str, dict[str, list[tuple[str, str]]]] = {}
    for path in sorted(Path(args.dir).glob("*.json")):
        doc = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(doc, dict):
            continue
        docs[path.name] = doc
        per_field: dict[str, list[tuple[str, str]]] = defaultdict(list)
        for key, entry in doc.items():
            if not isinstance(entry, dict):
                continue
            for field, value in entry.items():
                if field in URL_FIELDS and isinstance(value, str) and value.startswith("http"):
                    rel = rel_path(value)
                    per_field[field].append((key, rel or value))
        wanted[path.name] = per_field

    unique = sorted({
        rel for fields in wanted.values() for items in fields.values()
        for _key, rel in items if not rel.startswith("FOREIGN:")
    })
    print(f"{len(unique):,} unique paths to verify")

    existing: set[str] = set()
    for index in range(0, len(unique), args.batch):
        chunk = unique[index : index + args.batch]
        for attempt in range(5):
            try:
                info = api.get_paths_info(REPO, chunk, repo_type="dataset")
                existing.update(item.path for item in info)
                break
            except Exception as exc:  # noqa: BLE001
                print(f"  retry batch {index // args.batch}: {type(exc).__name__} {exc}")
                time.sleep(4 * (attempt + 1))
        print(f"  checked {min(index + args.batch, len(unique)):,}/{len(unique):,}", end="\r")

    print(f"\n{len(existing):,} paths confirmed on the Hub\n")

    report = []
    total_broken = 0
    for name, per_field in wanted.items():
        entry_doc = docs[name]
        filled_total: Counter = Counter()
        blank_total: Counter = Counter()
        for entry in entry_doc.values():
            if not isinstance(entry, dict):
                continue
            for field, value in entry.items():
                if field in URL_FIELDS:
                    if isinstance(value, str) and value.startswith("http"):
                        filled_total[field] += 1
                    else:
                        blank_total[field] += 1

        parts, broken_here = [], 0
        for field, items in sorted(per_field.items()):
            gone = [(k, rel) for k, rel in items
                    if rel.startswith("FOREIGN:") or rel not in existing]
            broken_here += len(gone)
            parts.append(f"{field}={len(items) - len(gone)}/{len(items) + blank_total[field]}")
            if gone:
                report.append({"file": name, "field": field, "broken": len(gone),
                               "examples": [g[1] for g in gone[:5]]})
        total_broken += broken_here
        flag = f"   <-- {broken_here} broken" if broken_here else ""
        print(f"{name:24s} {' '.join(parts):<74}{flag}")

    if report:
        print("\n=== broken links ===")
        for row in report:
            print(f"  {row['file']} · {row['field']}: {row['broken']}")
            for example in row["examples"]:
                print(f"      {example}")

    print(f"\nbroken links total: {total_broken}")
    if args.json:
        Path(args.json).write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0 if total_broken == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
