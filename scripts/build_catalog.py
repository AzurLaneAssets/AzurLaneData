"""Merge all shard indexes into a human-readable, classified catalogue.

Outputs (all under ``--out``):

* ``catalog.json``           controlled vocabulary + library-wide statistics
* ``by-category/<id>.json``  one queryable file per content type
* ``README.md``              the human entry point stored under ``index/``
* ``card.md``                the HuggingFace dataset card (uploaded as README.md)

The shard indexes are the system of record. Nothing here changes where files
live; the catalogue only adds descriptive / structural / administrative
metadata on top of the fixed directory tree.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from taxonomy import (  # noqa: E402
    CATEGORIES,
    CATEGORY_IDS,
    DERIVATIONS,
    SOURCES,
    SUBJECTS,
    classify,
)

REPO = "w3cww/AzurLaneData"
INDEX_PATH = "index"
SHARD_TO_OUT = {}


def load_shard_map() -> None:
    from shards import build_shards

    for item in build_shards():
        SHARD_TO_OUT[(item["client"], item["shard"])] = item["out"]


def add_previews(api, collections: list[dict]) -> int:
    """Attach up to three real image URLs to each collection.

    A folder path alone does not tell a reader what the assets look like. The
    hub tree API gives us concrete files; only the first level is listed so a
    catalogue rebuild stays cheap.
    """
    import urllib.parse

    image_suffixes = (".png", ".jpg", ".jpeg", ".webp")
    added = 0
    for row in collections:
        urls: list[str] = []
        path = row.get("path") or ""
        if not path:
            continue
        levels = [path]
        try:
            first = list(api.list_repo_tree(REPO, path_in_repo=path, repo_type="dataset"))
        except Exception:  # noqa: BLE001
            first = []
        folders = [i.path for i in first if i.__class__.__name__ == "RepoFolder"][:2]
        levels.extend(folders)
        for level in levels:
            try:
                items = list(api.list_repo_tree(REPO, path_in_repo=level, repo_type="dataset"))
            except Exception:  # noqa: BLE001
                continue
            for item in items:
                if getattr(item, "size", None) is None:
                    continue
                if item.path.lower().endswith(image_suffixes):
                    urls.append(
                        f"https://huggingface.co/datasets/{REPO}/resolve/main/"
                        + urllib.parse.quote(item.path, safe="/")
                    )
                    if len(urls) == 3:
                        break
            if len(urls) == 3:
                break
        if urls:
            row["preview_urls"] = urls
            added += 1
    return added


def read_indexes(index_dir: Path) -> list[dict]:
    docs = []
    for path in sorted(index_dir.glob("*.json")):
        if path.name in {"catalog.json"}:
            continue
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            continue
        if "client" not in doc or "shard" not in doc:
            continue
        docs.append(doc)
    return docs


def normalise(doc: dict) -> list[dict]:
    """Accept both the new classified index and the legacy flat one."""
    client = doc["client"]
    shard = doc["shard"]
    out = SHARD_TO_OUT.get((client, shard)) or SHARD_TO_OUT.get((client, shard.replace("shared-", "")))
    if not out:
        if shard.startswith("shared-"):
            out = "shared/" + shard[len("shared-") :]
        else:
            out = f"{shard}/{client}"
    source = "shared" if shard.startswith("shared-") else client

    if doc.get("collections"):
        entries = []
        for col in doc["collections"]:
            item = dict(col)
            # taxonomy.py is the single source of truth for naming; a cached
            # classification in an older shard index must not survive an edit.
            item.update(classify(item["directory"]))
            item["source"] = source
            item["client"] = client
            item["shards"] = [shard]
            item["path"] = f"{out}/{item['directory']}".rstrip("/")
            entries.append(item)
        return entries

    # Legacy index: rebuild collections by folding the flat folder map.
    grouped: dict[str, dict] = {}
    columns = doc.get("folder_columns") or ["images", "other", "bytes"]
    for folder, values in (doc.get("folders") or {}).items():
        top = folder.split("/")[0]
        if isinstance(values, dict):
            images = values.get("images", 0)
            data = values.get("other", values.get("data_files", 0))
            size = values.get("bytes", 0)
        else:
            images = values[columns.index("images")] if "images" in columns else values[0]
            data = values[columns.index("data_files")] if "data_files" in columns else (
                values[columns.index("other")] if "other" in columns else 0
            )
            size = values[columns.index("bytes")] if "bytes" in columns else values[-1]
        row = grouped.setdefault(
            top,
            {"images": 0, "data_files": 0, "bytes": 0, "bundles": 0, "examples": []},
        )
        row["images"] += images
        row["data_files"] += data
        row["bytes"] += size
        row["bundles"] += 1
        if len(row["examples"]) < 3:
            row["examples"].append(folder if folder == top else folder[len(top) + 1 :])
    entries = []
    for top, row in grouped.items():
        facets = classify(top)
        entries.append(
            {
                **facets,
                "derivation": "source",
                "source": source,
                "client": client,
                "shards": [shard],
                "path": f"{out}/{top}".rstrip("/"),
                "images": row["images"],
                "data_files": row["data_files"],
                "bytes": row["bytes"],
                "bundles": row["bundles"],
                "example_folders": row["examples"],
            }
        )
    return entries


def merge(entries: list[dict]) -> list[dict]:
    keyed: dict[tuple[str, str], dict] = {}
    for item in entries:
        key = (item["source"], item["directory"])
        row = keyed.get(key)
        if row is None:
            row = dict(item)
            row["shards"] = list(item["shards"])
            keyed[key] = row
            continue
        for field in ("images", "data_files", "bytes", "bundles"):
            row[field] += item[field]
        for s in item["shards"]:
            if s not in row["shards"]:
                row["shards"].append(s)
        if not row.get("example_folders") and item.get("example_folders"):
            row["example_folders"] = item["example_folders"]
    rows = sorted(keyed.values(), key=lambda r: (-r["images"], -r["bytes"], r["path"]))
    for row in rows:
        row["shards"] = sorted(row["shards"])
    return rows


def human(n: int) -> str:
    if n >= 1_000_000_000:
        return f"{n / 1e9:.1f} GB"
    if n >= 1_000_000:
        return f"{n / 1e6:.1f} MB"
    if n >= 1_000:
        return f"{n / 1e3:.1f} KB"
    return str(n)


def table(headers: list[str], rows: list[list[str]]) -> str:
    out = ["| " + " | ".join(headers) + " |", "|" + "|".join(["---"] * len(headers)) + "|"]
    out += ["| " + " | ".join(r) + " |" for r in rows]
    return "\n".join(out)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--index-dir", default="tmp_idx")
    parser.add_argument("--out", default="catalog_out")
    parser.add_argument("--from-hub", action="store_true", help="拉取 HF 上全部分片索引")
    parser.add_argument("--previews", action="store_true", help="给每个资源组附加真实图片直链")
    parser.add_argument("--publish", action="store_true")
    parser.add_argument(
        "--upgrade-shards",
        action="store_true",
        help="同时把旧版分片索引推回 HF；默认只写本地，避免和正在运行的覆盖",
    )
    parser.add_argument("--token", default="")
    args = parser.parse_args()

    token = args.token or __import__("os").environ.get("HF_TOKEN", "")
    index_dir = Path(args.index_dir)
    if args.from_hub:
        from huggingface_hub import HfApi, hf_hub_download

        api = HfApi(token=token)
        index_dir = Path(args.out) / "_indexes"
        index_dir.mkdir(parents=True, exist_ok=True)
        names = [
            i.path.split("/")[-1]
            for i in api.list_repo_tree(REPO, path_in_repo=INDEX_PATH, repo_type="dataset")
            if i.path.endswith(".json") and not i.path.endswith("/catalog.json")
        ]
        for name in names:
            source = Path(hf_hub_download(REPO, f"{INDEX_PATH}/{name}", repo_type="dataset", token=token))
            (index_dir / name).write_bytes(source.read_bytes())
        print(f"fetched {len(names)} shard indexes from hub")

    load_shard_map()
    docs = read_indexes(index_dir)
    if not docs:
        print("no shard indexes found")
        return 2
    rows = merge([entry for doc in docs for entry in normalise(doc)])
    if not rows:
        print("no collections found")
        return 2
    generated = datetime.now(timezone.utc).isoformat()

    if args.previews:
        from huggingface_hub import HfApi

        api = api if "api" in locals() else HfApi(token=token)
        count = add_previews(api, rows)
        print(f"attached {count} preview URLs")

    out = Path(args.out)
    (out / "by-category").mkdir(parents=True, exist_ok=True)
    (out / "shards").mkdir(parents=True, exist_ok=True)

    # Upgrade legacy shard indexes in place. No asset re-export is needed: the
    # folder aggregates already contain everything the v2 schema needs.
    upgraded = 0
    for doc in docs:
        if doc.get("schema") == "azurlane.shard-index/2":
            continue
        client, shard = doc["client"], doc["shard"]
        entries = normalise(doc)
        collections = []
        for item in entries:
            collections.append(
                {
                    key: item[key]
                    for key in (
                        "directory", "content_type", "subject", "name_zh", "name_en",
                        "declared", "derivation", "images", "data_files", "bytes",
                        "bundles", "example_folders",
                    )
                    if key in item
                }
            )
        collections.sort(key=lambda x: (-x["images"], -x["bytes"], x["directory"]))
        folder_columns = ["images", "data_files", "bytes"]
        folders = {}
        for folder, values in (doc.get("folders") or {}).items():
            if isinstance(values, dict):
                folders[folder] = [
                    values.get("images", 0),
                    values.get("other", values.get("data_files", 0)),
                    values.get("bytes", 0),
                ]
            else:
                folders[folder] = list(values)
        upgraded_doc = {
            "schema": "azurlane.shard-index/2",
            "description": "分片索引：collections 是分类后的资源组，folders 是紧凑的明细数组",
            "client": client,
            "shard": shard,
            "server_version": doc.get("server_version", ""),
            "generated_at": generated,
            "facets": {
                "content_type": [c for c in CATEGORIES if c["id"] in {e["content_type"] for e in collections}],
                "subject": [s for s in SUBJECTS if s["id"] in {e["subject"] for e in collections}],
                "source": "shared" if shard.startswith("shared-") else client,
            },
            "summary": {
                "collections": len(collections),
                "bundles": len(folders),
                "images": sum(c["images"] for c in collections),
                "data_files": sum(c["data_files"] for c in collections),
                "bytes": sum(c["bytes"] for c in collections),
            },
            "collections": collections,
            "folder_columns": folder_columns,
            "folders": folders,
        }
        (out / "shards" / f"{client}-{shard}.json").write_text(
            json.dumps(upgraded_doc, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        upgraded += 1
    print(f"upgraded {upgraded} legacy shard indexes")

    total_images = sum(r["images"] for r in rows)
    total_data = sum(r["data_files"] for r in rows)
    total_bytes = sum(r["bytes"] for r in rows)

    by_cat: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        by_cat[row["content_type"]].append(row)

    # 1. by-category/<id>.json -- the query layer for one content type.
    for category in CATEGORIES:
        cid = category["id"]
        items = sorted(by_cat.get(cid, []), key=lambda r: (-r["images"], -r["bytes"]))
        payload = {
            "schema": "azurlane.category/1",
            "description": f"{category['name_zh']}：按来源服务器与题材分面列出的资源组",
            "id": cid,
            "name_zh": category["name_zh"],
            "name_en": category["name_en"],
            "generated_at": generated,
            "summary": {
                "collections": len(items),
                "images": sum(r["images"] for r in items),
                "data_files": sum(r["data_files"] for r in items),
                "bytes": sum(r["bytes"] for r in items),
            },
            "facets": {
                "sources": sorted({r["source"] for r in items}),
                "subjects": sorted({r["subject"] for r in items}),
                "derivations": sorted({r["derivation"] for r in items}),
            },
            "collections": items,
        }
        (out / "by-category" / f"{cid}.json").write_text(
            json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    # 2. catalog.json -- controlled vocabulary and the top-level summary.
    cat_rows = []
    for category in CATEGORIES:
        items = by_cat.get(category["id"], [])
        cat_rows.append(
            {
                **category,
                "path": f"{INDEX_PATH}/by-category/{category['id']}.json",
                "collections": len(items),
                "images": sum(r["images"] for r in items),
                "data_files": sum(r["data_files"] for r in items),
                "bytes": sum(r["bytes"] for r in items),
                "sources": sorted({r["source"] for r in items}),
            }
        )
    source_rows = []
    for source in SOURCES:
        items = [r for r in rows if r["source"] == source["id"]]
        if not items:
            continue
        source_rows.append(
            {
                **source,
                "collections": len(items),
                "images": sum(r["images"] for r in items),
                "data_files": sum(r["data_files"] for r in items),
                "bytes": sum(r["bytes"] for r in items),
            }
        )

    catalog = {
        "schema": "azurlane.catalog/1",
        "description": "碧蓝航线美术资源总目录：受控词表 + 分类统计 + 查询入口",
        "generated_at": generated,
        "reading_guide": {
            "content_type": "资源是什么（12 个互斥的受控值）",
            "subject": "资源关于什么（与类型正交）",
            "source": "来自哪个服务器的构建；shared 表示语言无关、统一取 CN",
            "derivation": "原始贴图 / 图集切片 / 碎片还原 / 姿势渲染 / 音频转码",
            "declared": "yes 表示该目录已在词表中登记；fallback 表示尚未人工确认",
        },
        "controlled_vocabulary": {
            "content_type": CATEGORIES,
            "subject": SUBJECTS,
            "source": SOURCES,
            "derivation": DERIVATIONS,
        },
        "summary": {
            "collections": len(rows),
            "images": total_images,
            "data_files": total_data,
            "bytes": total_bytes,
            "undeclared_collections": sum(1 for r in rows if r["declared"] != "yes"),
        },
        "by_content_type": cat_rows,
        "by_source": source_rows,
        "query": {
            "by_category": "index/by-category/<content_type>.json",
            "by_shard": "index/<CLIENT>-<SHARD>.json",
            "file_listing": "https://huggingface.co/api/datasets/w3cww/AzurLaneData/tree/main/<path>",
        },
    }
    (out / "catalog.json").write_text(
        json.dumps(catalog, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    subject_zh = {s["id"]: s["name_zh"] for s in SUBJECTS}
    source_zh = {s["id"]: s["name_zh"] for s in SOURCES}

    def find_path(directory: str, source: str | None = None) -> str:
        for row in rows:
            if row["directory"] == directory and (source is None or row["source"] == source):
                return row["path"]
        return f"<{directory} 未收录>"

    # 3. index/README.md -- the human-facing table of contents.
    lines = [
        "# 资源索引",
        "",
        f"生成于 {generated[:19].replace('T', ' ')} UTC · 共 **{len(rows)}** 个资源组 · "
        f"**{total_images:,}** 张图片 · **{total_data:,}** 个数据/音轨 · **{human(total_bytes)}**",
        "",
        "这里按**资源类型**分类，而不是按 bundle 名罗列。每个资源组只有一个固定存放位置；",
        "类型、题材、来源、派生方式是挂在它上面的标签，可以交叉查询。",
        "",
        "## 按类型浏览",
        "",
        table(
            ["类型", "说明", "资源组", "图片", "数据/音轨", "体积", "入口"],
            [
                [
                    f"**{c['name_zh']}**",
                    c["description"],
                    str(c["collections"]),
                    f"{c['images']:,}",
                    f"{c['data_files']:,}",
                    human(c["bytes"]),
                    f"[`by-category/{c['id']}.json`](by-category/{c['id']}.json)",
                ]
                for c in cat_rows
                if c["images"] or c["data_files"]
            ],
        ),
        "",
        "## 按来源浏览",
        "",
        table(
            ["来源", "资源组", "图片", "数据/音轨", "体积", "路径"],
            [
                [s["name_zh"], str(s["collections"]), f"{s['images']:,}", f"{s['data_files']:,}", human(s["bytes"]), f"`{s['id']}`"]
                for s in source_rows
            ],
        ),
        "",
        "## 各类包含什么",
        "",
    ]
    for category in CATEGORIES:
        items = sorted(by_cat.get(category["id"], []), key=lambda r: (-r["images"], -r["bytes"]))
        if not items:
            continue
        lines += [
            f"### {category['name_zh']} · {category['name_en']}",
            "",
            category["description"] + "。",
            "",
            table(
                ["资源组", "题材", "来源", "图片", "数据", "bundle", "样例", "路径"],
                [
                    [
                        r["name_zh"],
                        subject_zh.get(r["subject"], r["subject"]),
                        source_zh.get(r["source"], r["source"]),
                        f"{r['images']:,}",
                        f"{r['data_files']:,}",
                        f"{r['bundles']:,}",
                        "[图](" + r["preview_urls"][0] + ")" if r.get("preview_urls") else "—",
                        f"`{r['path']}/`",
                    ]
                    for r in items[:8]
                ],
            ),
            "",
        ]
        if len(items) > 8:
            lines += [f"其余 {len(items) - 8} 个资源组见 [`by-category/{category['id']}.json`](by-category/{category['id']}.json)。", ""]

    lines += [
        "## 常见查找路径",
        "",
        table(
            ["想找什么", "去哪里"],
            [
                ["舰娘全身立绘 / 表情差分", f"`{find_path('painting', 'shared')}/`"],
                ["Q 版小人（骨架、图集、站立渲染）", f"`{find_path('char', 'shared')}/`"],
                ["动态立绘", f"`{find_path('spinepainting', 'shared')}/`"],
                ["方形头像", f"`{find_path('squareicon', 'EN')}/`"],
                ["横条头像", f"`{find_path('herohrzicon', 'EN')}/`"],
                ["舰娘半身像", f"`{find_path('shipyardicon', 'EN')}/`"],
                ["装备图标", f"`{find_path('equips', 'EN')}/`"],
                ["道具图标", f"`{find_path('item', 'EN')}/`"],
                ["指挥喵研究所界面", f"`{find_path('catterystyle')}/`"],
                ["界面图标（按页切片）", f"`{find_path('ui', 'EN')}/<page>/`"],
                ["家具图标", f"`{find_path('furnitureicon', 'EN')}/`"],
                ["关卡地图", f"`{find_path('map', 'EN')}/`"],
                ["BGM / 语音", f"`{find_path('cue', 'shared')}/`"],
            ],
        ),
        "",
        "## 字段含义",
        "",
        "- `content_type`：资源是什么，12 个受控值，互斥。",
        "- `subject`：资源关于什么，与类型正交（舰娘 / 装备 / 指挥喵 / 活动 …）。",
        "- `source`：来自哪个服的构建。`shared` 表示语言无关，统一取国服。",
        "- `derivation`：`source` 原始贴图、`sliced` 图集切片、`reconstructed` 碎片还原、",
        "  `rendered` 姿势渲染、`decoded` 音频转码。",
        "- `declared`：`yes` 表示目录已在词表登记；`fallback` 表示名称尚未人工确认。",
        "",
        "## 机器读取",
        "",
        "- 总目录：`catalog.json`",
        "- 单类型：`by-category/<id>.json`",
        "- 单分片：`<CLIENT>-<SHARD>.json`（含紧凑的 `folders` 明细数组）",
        "- 文件级列表：[HuggingFace Tree API](https://huggingface.co/docs/huggingface_hub/main/en/package_reference/hf_api#huggingface_hub.HfApi.list_repo_tree)",
        "",
    ]
    (out / "README.md").write_text("\n".join(lines), encoding="utf-8")

    # 4. Dataset card. Kept short on purpose: this is the first thing a visitor
    # sees, so it must answer "what is here" before explaining how it was made.
    card = [
        "---",
        "license: unknown",
        "pretty_name: Azur Lane Art Assets",
        "---",
        "",
        "# 碧蓝航线美术资源库",
        "",
        f"**约 {total_images / 10000:.1f} 万** 张图片 · **约 {total_data / 10000:.1f} 万** 个骨架/配置/音频文件 · "
        f"**{human(total_bytes)}** · 五服 UI + 跨服通用美术资源，随游戏版本自动更新。",
        "",
        f"<sub>统计时间 {generated[:10]}（UTC），数字由各分片索引汇总；"
        "分片在重建索引之后仍有补齐，因此与逐文件计数可能有 1% 以内偏差。"
        "精确到目录的数字见 [`index/catalog.json`](index/catalog.json)，"
        "逐条资源与直链见 [`index/by-category/`](index/by-category)。</sub>",
        "",
        "> 📖 **完整分类目录：[`index/README.md`](index/README.md)** · "
        "机器可读总表：[`index/catalog.json`](index/catalog.json)",
        "",
        "> 🧩 **按游戏实体查：[`entity/README.md`](entity/README.md)** · "
        "装备、技能、舰娘皮肤、指挥喵、BGM、台词各一个 JSON，舰娘带 EN/CN/JP/KR/TW 五服名字。",
        "",
        "## 按类型找",
        "",
        table(
            ["类型", "内容", "图片 / 数据", "入口"],
            [
                [f"**{c['name_zh']}**", c["description"], f"{c['images']:,} / {c['data_files']:,}", f"[`index/by-category/{c['id']}.json`](index/by-category/{c['id']}.json)"]
                for c in cat_rows
                if c["images"] or c["data_files"]
            ],
        ),
        "",
        "## 目录约定",
        "",
        "```text",
        "shared/           语言无关，取自国服：立绘 / Q版小人 / 动态立绘 / 宿舍 / 岛屿 / 音频",
        "ui/<CLIENT>/      五服各自的本地化界面，按页切片",
        "world/<CLIENT>/   五服各自的图标、地图、家具、章节插画",
        "index/            分类目录与分片索引（本页的索引入口）",
        "state/            增量同步用的 hash 版本记录",
        "```",
        "",
        "`CLIENT` 为 `EN` / `CN` / `JP` / `KR` / `TW`。",
        "",
        "## 处理方式",
        "",
        "- SpriteAtlas 按 `textureRect` 切片，一图一文件；",
        "- 立绘碎片用 `-mesh.obj` 的 UV 重新拼回整图；",
        "- Q 版小人保留 Spine 骨架与图集，并附站立姿势 PNG；",
        "- `cue/*.b` 是 CRI ACB 容器，用 vgmstream 解码后转 Ogg Vorbis。",
        "",
        "## 说明",
        "",
        "资源版权归 Manjuu / Yongshi / Yostar 所有，仅供个人非商业存档与研究使用。",
        "",
    ]
    (out / "card.md").write_text("\n".join(card), encoding="utf-8")

    print(f"catalog built: {len(rows)} collections, {len(cat_rows)} categories -> {out}")

    if args.publish:
        from huggingface_hub import CommitOperationAdd, HfApi

        api = HfApi(token=token)
        operations = []
        for path in sorted(out.rglob("*")):
            if path.is_file() and not path.relative_to(out).as_posix().startswith("_indexes/"):
                rel = path.relative_to(out).as_posix()
                if path.name == "card.md":
                    target = "README.md"
                elif rel.startswith("shards/"):
                    if not args.upgrade_shards:
                        continue
                    target = f"{INDEX_PATH}/{rel[len('shards/'):]}"
                else:
                    target = f"{INDEX_PATH}/{rel}"
                operations.append(CommitOperationAdd(path_or_fileobj=str(path), path_in_repo=target))
        api.create_commit(
            repo_id=REPO,
            repo_type="dataset",
            operations=operations,
            commit_message="Rebuild classified asset catalogue",
        )
        print(f"published {len(operations)} catalogue files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
