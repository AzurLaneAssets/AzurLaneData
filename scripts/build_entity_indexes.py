"""Build entity-keyed JSON indexes that mirror Fernando2603/AzurLane.

The reference repo publishes one JSON per game entity (equipment, skill,
ship skin, meowfficer, BGM, voiceline). Every record carries human-readable
metadata and a direct link to the asset. This builder produces the same
shape from two inputs:

* the reference JSON files, used as the English metadata baseline;
* the five-server Lua config tables, used for canonical names and IDs;
* this project's HuggingFace dataset, used for the asset URLs.

Unlike the reference, ship records include names in all five client
languages, and every link points at our own dataset.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lua_tables import parse_file  # noqa: E402

CLIENTS = ("EN", "CN", "JP", "KR", "TW")
REPO = "w3cww/AzurLaneData"
HF_BASE = f"https://huggingface.co/datasets/{REPO}/resolve/main"
REF_BASE = "https://raw.githubusercontent.com/Fernando2603/AzurLane/main"
REF_NAMES = (
    "bgm", "bgm_link", "equipment", "equipment_icon", "equipment_skill",
    "meowfficer", "meowfficer_list", "meowfficer_talent", "meowfficer_talent_list",
    "ship_skin", "ship_skin_list", "skill", "skill_icon", "skin", "skin_list",
    "voiceline", "voicelink",
)
TREE_PREFIXES = (
    "shared/audio/cue",
    "shared/painting/painting",
    "shared/char/char",
    "ui/EN/equips",
    "ui/EN/skillicon",
    "world/EN/item",
    "ui/EN/qicon",
    "ui/EN/herohrzicon",
    "ui/EN/shipyardicon",
    "ui/EN/squareicon",
    "ui/EN/commandericon",
    "ui/EN/commanderhrz",
    "ui/EN/commanderskillicon",
    "ui/EN/commandertalenticon",
    "ui/EN/catterystyle",
    "ui/EN/bg",
    "ui/EN/commonbg",
    "ui/EN/helpbg",
    "ui/EN/loadingbg",
    "ui/EN/lotterybg",
    "ui/EN/worldhelpbg",
    "world/EN/newloading",
)


def link(path: str | None) -> str | None:
    if not path:
        return None
    return HF_BASE + "/" + urllib.parse.quote(path, safe="/")


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def fetch_refs(ref_dir: Path) -> None:
    ref_dir.mkdir(parents=True, exist_ok=True)
    for name in REF_NAMES:
        target = ref_dir / f"{name}.json"
        if target.is_file() and target.stat().st_size > 100:
            continue
        for attempt in range(4):
            try:
                req = urllib.request.Request(
                    f"{REF_BASE}/{name}.json", headers={"User-Agent": "azl-index-builder"}
                )
                target.write_bytes(urllib.request.urlopen(req, timeout=180).read())
                break
            except Exception as error:  # noqa: BLE001
                if attempt == 3:
                    raise RuntimeError(f"cannot fetch {name}.json: {error}") from error
                time.sleep(2 + 3 * attempt)


def load_configs(cache: Path) -> dict[str, dict[str, dict]]:
    tables: dict[str, dict[str, dict]] = {}
    for client in CLIENTS:
        root = cache / client
        tables[client] = {
            "ship": parse_file(root / "ship_data_statistics.lua"),
            "skin": parse_file(root / "ship_skin_template.lua"),
            "equip": parse_file(root / "equip_data_statistics.lua"),
            "equip_template": parse_file(root / "equip_data_template.lua"),
            "skill": parse_file(root / "skill_data_template.lua"),
            "commander": parse_file(root / "commander_data_template.lua"),
            "commander_skill": parse_file(root / "commander_skill_template.lua"),
            "commander_ability": parse_file(root / "commander_ability_template.lua"),
        }
    return tables


def first_names(records: dict[str, dict], name_key: str = "name") -> dict[str, str]:
    """One canonical name per ID, preferring the lowest numeric key."""
    out: dict[str, str] = {}
    for key in sorted(records, key=lambda k: (not k.isdigit(), int(k) if k.isdigit() else k)):
        value = records[key].get(name_key)
        if isinstance(value, str) and value.strip():
            out[key] = value.strip()
    return out


def ship_names(tables) -> dict[str, dict[str, str]]:
    gid_names: dict[str, dict[str, str]] = defaultdict(dict)
    for client in CLIENTS:
        for record in tables[client]["ship"].values():
            skin_id = record.get("skin_id")
            name = record.get("name")
            if not skin_id or not isinstance(name, str) or not name.strip():
                continue
            gid = str(int(skin_id) // 10)
            gid_names[gid].setdefault(client, name.strip())
    return dict(gid_names)


def load_asset_paths(api, cache_file: Path) -> list[str]:
    if cache_file.is_file():
        return json.loads(cache_file.read_text(encoding="utf-8"))
    paths: list[str] = []
    for prefix in TREE_PREFIXES:
        print(f"listing {prefix}", flush=True)
        try:
            for item in api.list_repo_tree(REPO, path_in_repo=prefix, repo_type="dataset", recursive=True):
                if getattr(item, "size", None) is not None:
                    paths.append(item.path)
        except Exception as error:  # noqa: BLE001
            print(f"  listing failed: {error}")
    cache_file.parent.mkdir(parents=True, exist_ok=True)
    cache_file.write_text(json.dumps(paths, ensure_ascii=False), encoding="utf-8")
    return paths


def build_asset_maps(paths: list[str]) -> dict:
    by_dir: dict[str, list[str]] = defaultdict(list)
    by_stem: dict[str, str] = {}
    for path in paths:
        head, _, name = path.rpartition("/")
        by_dir[head].append(path)
        stem = name.rsplit(".", 1)[0]
        if stem.isdigit() and stem not in by_stem:
            by_stem[stem] = path

    bgm: dict[str, str] = {}
    voice: dict[tuple[str, str], str] = {}
    for folder, files in by_dir.items():
        if not folder.startswith("shared/audio/cue/") or folder.count("/") != 3:
            continue
        cue = folder.rsplit("/", 1)[-1].lower()
        target = next((p for p in files if p.lower().endswith(".ogg")), None)
        if not target:
            continue
        if cue.startswith("bgm-"):
            bgm.setdefault(cue[4:], target)
        elif cue.startswith("cv-") and cue.count("-") >= 2:
            _, skin, event = cue.split("-", 2)
            voice.setdefault((skin, event), target)
            # Game cue names use the ship group, while entity indexes use the
            # skin ID (gid * 10). Register both spellings.
            if skin.isdigit():
                voice.setdefault((str(int(skin) * 10), event), target)

    # Most voice cues are one bundle per event (cv-<gid>/<event>.ogg), but the
    # reference indexes name events slightly differently (main1 vs main_1).
    # Keep a per-file lookup so those aliases can be resolved without guessing.
    voice_files: dict[str, dict[str, str]] = defaultdict(dict)
    for path in paths:
        parts = path.split("/")
        if len(parts) < 4 or parts[1] != "audio" or parts[2] != "cue":
            continue
        cue = parts[3]
        if not cue.startswith("cv-"):
            continue
        rest = cue[3:]
        if "-" in rest:
            gid, group = rest.split("-", 1)
            voice_files[gid].setdefault(group, path)
            if len(parts) > 4:
                voice_files[gid].setdefault(f"{group}/{parts[4].rsplit('.', 1)[0]}", path)
        elif len(parts) > 4 and parts[4].lower().endswith(".ogg"):
            voice_files[rest].setdefault(parts[4].rsplit(".", 1)[0], path)

    # Paintings are mostly flat: shared/painting/painting/<name>.png.
    painting_dirs: dict[str, str] = {}
    for path in by_dir.get("shared/painting/painting", []):
        if path.lower().endswith(".png"):
            painting_dirs.setdefault(path.rsplit("/", 1)[-1].rsplit(".", 1)[0], path)
    for folder, files in by_dir.items():
        if folder.startswith("shared/painting/painting/"):
            base = folder.rsplit("/", 1)[-1]
            first = next((p for p in files if p.lower().endswith(".png")), None)
            if first:
                for candidate in (base, base.replace("_tex", ""), base.replace("_n_tex", "_n")):
                    painting_dirs.setdefault(candidate, first)

    chibi: dict[str, str] = {}
    for path in paths:
        if "/rendered/" not in path or not path.startswith("shared/char/char/"):
            continue
        if not path.lower().endswith(".png"):
            continue
        stem = path.split("/")[3]
        chibi.setdefault(stem, path)

    # Skin icons are named after the painting, not the skin ID:
    # ui/EN/qicon/gin.png, ui/EN/shipyardicon/gin.png, ...
    prefix_stems: dict[tuple[str, str], str] = {}
    for path in paths:
        for prefix in TREE_PREFIXES:
            if not path.startswith(prefix + "/") or not path.lower().endswith(".png"):
                continue
            stem = path.rsplit("/", 1)[-1].rsplit(".", 1)[0]
            prefix_stems.setdefault((prefix, stem), path)

    equip_dirs: dict[str, str] = {}
    skill_dirs: dict[str, str] = {}
    for folder, files in by_dir.items():
        first = next((p for p in files if p.lower().endswith(".png")), None)
        if not first:
            continue
        stem = folder.rsplit("/", 1)[-1]
        if folder.startswith("ui/EN/equips/") and stem.isdigit():
            equip_dirs[stem] = first
        elif folder.startswith("ui/EN/skillicon/") and stem.isdigit():
            skill_dirs[stem] = first

    # Non-numeric stems (talent icons such as quzhu_paoji_1) need their own
    # lookup; the generic numeric map deliberately ignores them.
    named_stems: dict[str, str] = {}
    for path in paths:
        if not any(path.startswith(p + "/") for p in TREE_PREFIXES if p.startswith("ui/EN")):
            continue
        name = path.rsplit("/", 1)[-1]
        stem = name.rsplit(".", 1)[0]
        named_stems.setdefault(stem, path)

    return {
        "skill_dirs": skill_dirs,
        "named_stems": named_stems,
        "bgm": bgm,
        "voice": voice,
        "voice_files": voice_files,
        "painting": painting_dirs,
        "chibi": chibi,
        "prefix_stems": prefix_stems,
        "equip": equip_dirs,
        "stem": by_stem,
    }


def fix_stale_url(url: str, assets: dict):
    """Replace a leftover Fernando URL with one from this dataset, or null."""
    match = re.search(r"/images/background/([^/]+)\.png", url)
    if match:
        for prefix in (
            "ui/EN/bg", "ui/EN/commonbg", "ui/EN/helpbg", "ui/EN/loadingbg",
            "ui/EN/lotterybg", "ui/EN/worldhelpbg", "world/EN/newloading",
        ):
            path = assets["prefix_stems"].get((prefix, match.group(1)))
            if path:
                return link(path)
        return None
    match = re.search(r"/audio/bgm/([^/]+)\.ogg", url)
    if match:
        key = match.group(1).lower()
        return link(assets["bgm"].get(key))
    match = re.search(r"/images/meowfficer/skill/([^/]+)\.png", url)
    if match:
        return link(assets["prefix_stems"].get(("ui/EN/commanderskillicon", match.group(1))))
    return None


def localise(value, names: dict[str, dict[str, str]], key: str) -> None:
    found = names.get(str(key))
    if found:
        value["names"] = {c: found[c] for c in CLIENTS if c in found}


def rewrite_urls(value, assets: dict, ref_replace) -> None:
    if isinstance(value, dict):
        for key, item in list(value.items()):
            if isinstance(item, str) and "raw.githubusercontent.com/Fernando2603" in item:
                value[key] = ref_replace(item)
            else:
                rewrite_urls(item, assets, ref_replace)
    elif isinstance(value, list):
        for index, item in enumerate(value):
            rewrite_urls(item, assets, ref_replace)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config-cache", default="config_cache")
    parser.add_argument("--ref-dir", default="ref_cache")
    parser.add_argument("--asset-cache", default="entity_cache/asset_paths.json")
    parser.add_argument("--out", default="entity_out")
    parser.add_argument("--token", default="")
    parser.add_argument("--publish", action="store_true")
    args = parser.parse_args()

    import os

    token = args.token or os.environ.get("HF_TOKEN", "")
    ref_dir = Path(args.ref_dir)
    fetch_refs(ref_dir)
    refs = {name: load_json(ref_dir / f"{name}.json") for name in REF_NAMES}
    tables = load_configs(Path(args.config_cache))
    names = {
        "ship": ship_names(tables),
        "equip": {c: first_names(tables[c]["equip"]) for c in CLIENTS},
        "skill": {c: first_names(tables[c]["skill"]) for c in CLIENTS},
        "commander": {c: first_names(tables[c]["commander"]) for c in CLIENTS},
        "commander_skill": {c: first_names(tables[c]["commander_skill"]) for c in CLIENTS},
        "commander_ability": {c: first_names(tables[c]["commander_ability"]) for c in CLIENTS},
    }
    def ship_locales(gid) -> dict[str, str]:
        return names["ship"].get(str(gid), {})

    print(f"names: {len(names['ship'])} ships, {len(names['equip']['EN'])} equipment")

    if token:
        from huggingface_hub import HfApi

        api = HfApi(token=token)
        paths = load_asset_paths(api, Path(args.asset_cache))
    else:
        paths = json.loads(Path(args.asset_cache).read_text(encoding="utf-8"))
    assets = build_asset_maps(paths)
    print(
        f"assets: {len(assets['bgm'])} bgm, {len(assets['voice'])} voice, "
        f"{len(assets['painting'])} paintings, {len(assets['equip'])} equipment"
    )

    # ---------- BGM ----------
    bgm_out: dict[str, dict] = {}
    for key, meta in refs["bgm"].items():
        entry = dict(meta)
        path = assets["bgm"].get(key)
        entry["link"] = link(path)
        # The upstream JSON carries double-encoded Japanese titles. Our own
        # decoded files are named after the true stream title, so use that.
        entry["title"] = (
            path.rsplit("/", 1)[-1].rsplit(".", 1)[0] if path else key
        )
        bgm_out[key] = entry
    for key, path in assets["bgm"].items():
        if key not in bgm_out:
            bgm_out[key] = {"title": key, "link": link(path)}
    bgm_link_out = {k: v.get("link") for k, v in bgm_out.items() if v.get("link")}

    # ---------- Equipment ----------
    equipment_out: dict[str, dict] = {}
    for key, meta in refs["equipment"].items():
        entry = dict(meta)
        per_client = {c: names["equip"][c].get(key) for c in CLIENTS}
        entry["names"] = {c: v for c, v in per_client.items() if v}
        old = meta.get("icon") or ""
        if "/images/equipment/" in old:
            icon_id = old.rsplit("/", 1)[-1].rsplit(".", 1)[0]
            new = assets["equip"].get(icon_id) or assets["stem"].get(icon_id)
            entry["icon"] = link(new)
        equipment_out[key] = entry
    equipment_icon_out = {
        key: value.get("icon") for key, value in equipment_out.items() if value.get("icon")
    }
    equipment_skill_out = dict(refs["equipment_skill"])

    # ---------- Skill ----------
    skill_out: dict[str, dict] = {}
    for key, meta in refs["skill"].items():
        entry = dict(meta)
        entry["names"] = {
            c: names["skill"][c][key] for c in CLIENTS if names["skill"][c].get(key)
        }
        if isinstance(entry.get("icon"), str) and "raw.githubusercontent.com/Fernando2603" in entry["icon"]:
            entry["icon"] = None
        path = assets["stem"].get(str(key)) or assets["skill_dirs"].get(str(key))
        if path:
            entry["icon"] = link(path)
        skill_out[key] = entry
    skill_icon_out = {
        key: value.get("icon") for key, value in skill_out.items() if value.get("icon")
    }

    # ---------- Meowfficer ----------
    meow_out: dict[str, dict] = {}
    for key, meta in refs["meowfficer"].items():
        entry = dict(meta)
        entry["names"] = {
            c: names["commander"][c][key] for c in CLIENTS if names["commander"][c].get(key)
        }
        commander = tables["EN"]["commander"].get(key, {})
        for field in ("image", "icon", "banner"):
            entry[field] = None
        painting = str(commander.get("painting") or "")
        if painting and painting in assets["painting"]:
            entry["image"] = link(assets["painting"][painting])
        if painting:
            path = assets["prefix_stems"].get(("ui/EN/commanderhrz", painting))
            if path:
                entry["banner"] = link(path)
        skill_id = str(meta.get("skill", {}).get("id") or key)
        skill_cfg = tables["EN"]["commander_skill"].get(skill_id, {})
        icon = str(skill_cfg.get("icon") or "")
        if icon:
            path = assets["stem"].get(icon) or assets["stem"].get(icon + ".png")
            if path:
                entry["icon"] = link(path)
        meow_out[key] = entry
    meow_list_out = [meow_out[k] for k in sorted(meow_out, key=lambda x: int(x) if x.isdigit() else x)]

    def talent_entry(meta: dict) -> dict:
        entry = dict(meta)
        key = str(entry.get("id") or "")
        if isinstance(entry.get("image"), str):
            entry["image"] = None
        cfg = tables["EN"]["commander_ability"].get(key, {})
        icon = str(cfg.get("icon") or "")
        path = (
            assets["named_stems"].get(icon)
            or assets["named_stems"].get(icon + ".png")
            or assets["stem"].get(icon)
        )
        if path:
            entry["image"] = link(path)
        entry["names"] = {
            c: names["commander_ability"][c][key]
            for c in CLIENTS
            if names["commander_ability"][c].get(key)
        }
        return entry

    talent_out = {k: talent_entry(v) for k, v in refs["meowfficer_talent"].items()}
    talent_list_out = [talent_entry(v) for v in refs["meowfficer_talent_list"]]

    # ---------- Skins ----------
    def skin_entry(meta: dict) -> dict:
        entry = dict(meta)
        key = str(entry.get("id") or "")
        gid = str(entry.get("gid") or "")
        cfg = tables["EN"]["skin"].get(key, {})
        locales = ship_locales(gid)
        entry["names"] = {c: locales[c] for c in CLIENTS if c in locales}
        painting = str(cfg.get("painting") or "")
        # Never leave a stale Fernando URL behind: every image field is either
        # a link into this dataset or null.
        for field in ("painting", "painting_n", "banner", "chibi", "icon", "qicon", "shipyard"):
            if field in entry and isinstance(entry[field], str):
                entry[field] = None
        if painting:
            for name in (painting, painting + "_n", painting + "_n_rw"):
                if assets["painting"].get(name):
                    entry["painting"] = link(assets["painting"][name])
                    break
            if assets["painting"].get(painting + "_n"):
                entry["painting_n"] = link(assets["painting"][painting + "_n"])
            if assets["chibi"].get(painting) or assets["chibi"].get(key):
                entry["chibi"] = link(assets["chibi"].get(painting) or assets["chibi"][key])
            icon_map = {
                "icon": "ui/EN/squareicon",
                "qicon": "ui/EN/qicon",
                "shipyard": "ui/EN/shipyardicon",
            }
            for field, prefix in icon_map.items():
                path = assets["prefix_stems"].get((prefix, painting))
                if path:
                    entry[field] = link(path)
            banner = assets["painting"].get(painting + "_hx") or assets["painting"].get(painting + "_rw")
            if banner:
                entry["banner"] = link(banner)
        return entry

    skin_out = {k: skin_entry(v) for k, v in refs["skin"].items()}
    skin_list_out = [skin_entry(v) for v in refs["skin_list"]]
    ship_skin_out: dict[str, dict] = {}
    for gid, meta in refs["ship_skin"].items():
        entry = dict(meta)
        locales = ship_locales(gid)
        entry["names"] = {c: locales[c] for c in CLIENTS if c in locales}
        skins = entry.get("skins")
        if isinstance(skins, dict):
            entry["skins"] = {k: skin_entry(v) for k, v in skins.items()}
        elif isinstance(skins, list):
            entry["skins"] = [skin_entry(v) for v in skins]
        ship_skin_out[gid] = entry
    ship_skin_list_out = [
        ship_skin_out[str(g["gid"])]
        for g in refs["ship_skin_list"]
        if str(g.get("gid")) in ship_skin_out
    ]

    # ---------- Voicelines ----------
    skin_to_gid = {
        key: str(value["ship_group"])
        for key, value in tables["EN"]["skin"].items()
        if str(value.get("ship_group") or "").isdigit()
    }
    voiceline_out: dict[str, dict] = {}
    voicelink_out: dict[str, dict] = {}
    for skin_id, events in refs["voiceline"].items():
        mapped: dict[str, dict] = {}
        links: dict[str, str] = {}
        for event, detail in events.items():
            item = dict(detail) if isinstance(detail, dict) else {"line": detail}
            path = assets["voice"].get((str(skin_id), event))
            if not path:
                gid = skin_to_gid.get(str(skin_id))
                if gid:
                    path = assets["voice"].get((gid, event))
            if not path and str(skin_id).isdigit():
                path = assets["voice"].get((str(int(skin_id) // 10), event))
            if not path:
                gids = [skin_to_gid.get(str(skin_id)), str(skin_id)]
                if str(skin_id).isdigit():
                    gids.append(str(int(skin_id) // 10))
                event_names = [event]
                match = re.match(r"([A-Za-z_]+)(\d+)$", event)
                if match:
                    event_names.append(f"{match.group(1)}_{match.group(2)}")
                alias = {"unlock": "get", "touch": "touch_1", "main": "home"}.get(event)
                if alias:
                    event_names.append(alias)
                for gid in gids:
                    if not gid:
                        continue
                    files = assets["voice_files"].get(gid, {})
                    for name in event_names:
                        if name in files:
                            path = files[name]
                            break
                    if not path:
                        for stem, candidate in files.items():
                            if stem.startswith(event):
                                path = candidate
                                break
                    if path:
                        break
            item["link"] = link(path)
            mapped[event] = item
            if path:
                links[event] = link(path)
        voiceline_out[skin_id] = mapped
        voicelink_out[skin_id] = links

    # Cross-server ship name table: gid -> names in every client language.
    ship_names_out: dict[str, dict] = {
        gid: {**locales, "gid": int(gid) if gid.isdigit() else gid}
        for gid, locales in sorted(
            names["ship"].items(), key=lambda item: int(item[0]) if item[0].isdigit() else item[0]
        )
    }

    outputs = {
        "ship_names": ship_names_out,
        "bgm": bgm_out,
        "bgm_link": bgm_link_out,
        "equipment": equipment_out,
        "equipment_icon": equipment_icon_out,
        "equipment_skill": equipment_skill_out,
        "meowfficer": meow_out,
        "meowfficer_list": meow_list_out,
        "meowfficer_talent": talent_out,
        "meowfficer_talent_list": talent_list_out,
        "ship_skin": ship_skin_out,
        "ship_skin_list": ship_skin_list_out,
        "skill": skill_out,
        "skill_icon": skill_icon_out,
        "skin": skin_out,
        "skin_list": skin_list_out,
        "voiceline": voiceline_out,
        "voicelink": voicelink_out,
    }

    # Sweep every nested field: no stale upstream URL may survive.
    for value in outputs.values():
        rewrite_urls(value, assets, lambda url: fix_stale_url(url, assets))

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    descriptions = {
        "ship_names": "舰娘编号 → 五服名字（EN/CN/JP/KR/TW）",
        "bgm": "BGM 元数据：标题、时长、码率、直链",
        "bgm_link": "BGM 名 → 音频直链",
        "equipment": "装备：名字、描述、稀有度、属性、技能、图标",
        "equipment_icon": "装备 ID → 图标直链",
        "equipment_skill": "装备技能：名字与描述",
        "meowfficer": "指挥喵：名字、属性、技能、立绘",
        "meowfficer_list": "指挥喵数组版",
        "meowfficer_talent": "指挥喵天赋：名字、效果、图标",
        "meowfficer_talent_list": "指挥喵天赋数组版",
        "ship_skin": "舰娘 → 全部皮肤（含五服名字、立绘、Q版）",
        "ship_skin_list": "舰娘皮肤数组版",
        "skill": "技能：名字、描述、图标、五服名字",
        "skill_icon": "技能 ID → 图标直链",
        "skin": "皮肤 ID → 立绘、横幅、Q版、图标直链",
        "skin_list": "皮肤数组版",
        "voiceline": "皮肤 ID → 台词事件（文本 + 语音直链）",
        "voicelink": "皮肤 ID → 台词事件语音直链",
    }
    lines = [
        "# 实体索引",
        "",
        "按游戏实体组织的 JSON，字段与 Fernando2603/AzurLane 保持一致，",
        "所有资源直链改为本数据集，舰娘和装备、技能、指挥喵均带五服名字。",
        "",
        "| 文件 | 条目 | 内容 |",
        "|---|---:|---|",
    ]
    for name, value in outputs.items():
        lines.append(f"| [`{name}.json`]({name}.json) | {len(value):,} | {descriptions.get(name, '')} |")
    lines += [
        "",
        "## 用法",
        "",
        "```python",
        'import requests',
        'base = "https://huggingface.co/datasets/w3cww/AzurLaneData/resolve/main/entity/"',
        'ships = requests.get(base + "ship_names.json").json()',
        'print(ships["20101"])   # 女将 / Amazon / アマゾン / 아마존 / 女將',
        'equip = requests.get(base + "equipment.json").json()["500"]',
        'print(equip["names"], equip["icon"])',
        "```",
        "",
        "名字来自五服官方配置表；资源链接指向 `shared/`、`ui/<CLIENT>/`、`world/<CLIENT>/`。",
        "",
    ]
    (out / "README.md").write_text("\n".join(lines), encoding="utf-8")
    for name, value in outputs.items():
        path = out / f"{name}.json"
        path.write_text(json.dumps(value, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"{name}: {len(value)} entries, {path.stat().st_size / 1e6:.2f} MB")

    if args.publish:
        from huggingface_hub import CommitOperationAdd, HfApi

        api = HfApi(token=token)
        files = sorted(out.glob("*.json")) + ([out / "README.md"] if (out / "README.md").is_file() else [])
        operations = [
            CommitOperationAdd(path_or_fileobj=str(p), path_in_repo=f"entity/{p.name}")
            for p in files
        ]
        api.create_commit(
            repo_id=REPO,
            repo_type="dataset",
            operations=operations,
            commit_message="Publish entity-keyed JSON indexes",
        )
        print(f"published {len(operations)} entity indexes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
