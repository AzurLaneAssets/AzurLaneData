"""Full Unity asset exporter for Azur Lane asset bundles.

Replaces ``azl extract``, which has three hard limitations:

1. It skips every texture whose container path contains ``char`` (chibi / Spine)
   and every texture named ``UISprite``.
2. It only dumps the raw ``Texture2D``. Sprite atlases are written as one big
   sheet instead of being sliced into individual icons.
3. A single zero-sized texture raises ``cannot write empty image`` and aborts
   the whole worker pool.

This exporter instead:

* reconstructs paintings from their mesh data (same algorithm as azlassets),
* slices ``SpriteAtlas`` sheets using each sprite's ``textureRect``,
* slices plain sprites that carry a valid rect,
* exports Spine skeletons (``.skel`` / ``.atlas``) plus their atlas regions,
* silently skips empty textures so one bad asset cannot kill a batch.
"""

from __future__ import annotations

import argparse
import re
import sys
import traceback
import warnings
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import UnityPy.config
from PIL import Image
from UnityPy import AssetsManager
from UnityPy.exceptions import UnityVersionFallbackWarning

UnityPy.config.FALLBACK_UNITY_VERSION = "2022.3.62f3"
warnings.simplefilter("ignore", UnityVersionFallbackWarning)
warnings.simplefilter("ignore", Image.DecompressionBombWarning)

# Directories whose textures are fragments of a larger painting and need the
# mesh based reconstruction before they make sense as an image.
PAINTING_TOPS = {
    "painting",
    "paintings",
    "paintingsother",
    "buildpainting",
    "guildpainting",
    "metapainting",
    "shoppainting",
    "activitypainting",
    "feastpainting",
    "commanderpainting",
}

# Bundles that hold Spine skeletons rather than plain images.
SPINE_TOPS = {"char", "spinepainting", "dorm3dchar", "feastchar"}

UNSAFE = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def safe_name(name: str, fallback: str = "unnamed") -> str:
    """Turn an asset name into something safe for a filesystem path."""
    cleaned = UNSAFE.sub("_", name).strip(" .")
    return cleaned or fallback


def save_image(image, target: Path) -> Path | None:
    """Save ``image`` to ``target``, returning ``None`` when it is empty."""
    if image is None:
        return None
    try:
        width, height = image.size
    except Exception:
        return None
    if width <= 0 or height <= 0:
        return None
    if image.mode not in ("RGBA", "RGB"):
        image = image.convert("RGBA")
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        image.save(target)
    except Exception:
        return None
    return target


def collect_objects(bundle_path: Path):
    """Read the interesting object types out of one asset bundle."""
    textures: dict[int, object] = {}
    atlas_map: dict[object, object] = {}
    sprites: list[object] = []
    text_assets: list[tuple[str, bytes]] = []

    manager = AssetsManager(str(bundle_path))
    for obj in manager.objects:
        kind = obj.type.name
        try:
            if kind == "Texture2D":
                textures[obj.path_id] = obj.read()
            elif kind == "SpriteAtlas":
                data = obj.read()
                for key, entry in data.m_RenderDataMap or []:
                    atlas_map[key] = entry
            elif kind == "Sprite":
                sprites.append(obj.read())
            elif kind == "TextAsset":
                data = obj.read()
                raw = data.m_Script
                if isinstance(raw, str):
                    raw = raw.encode("utf-8", "surrogateescape")
                name = data.m_Name or ""
                if name.endswith((".skel", ".atlas")):
                    text_assets.append((name, raw))
                elif name.endswith(".json") and b"\x00" not in raw[:64]:
                    text_assets.append((name, raw))
        except Exception:
            continue

    return textures, atlas_map, sprites, text_assets


def decode_texture(tex):
    """Decode a Texture2D into a PIL image, returning ``None`` on failure."""
    try:
        image = tex.image
    except Exception:
        return None
    if image is None:
        return None
    width, height = image.size
    if width <= 0 or height <= 0:
        return None
    return image


def slice_rect(image, rect, tex_w: int, tex_h: int):
    """Crop a Unity ``Rectf`` out of a texture (Unity origin is bottom-left)."""
    try:
        x, y = int(rect.x), int(rect.y)
        w, h = int(rect.width), int(rect.height)
    except Exception:
        return None
    if w <= 0 or h <= 0:
        return None
    if x < 0 or y < 0 or x + w > tex_w or y + h > tex_h:
        return None
    return image.crop((x, tex_h - y - h, x + w, tex_h - y))


def parse_atlas_regions(text: str):
    """Parse a Spine ``.atlas`` file into ``(name, x, y, w, h, rotate)`` entries."""
    regions = []
    current = None
    for raw_line in text.splitlines():
        if not raw_line.strip():
            continue
        if not raw_line.startswith((" ", "\t")):
            current = {"name": raw_line.strip()}
            regions.append(current)
            continue
        if current is None:
            continue
        key, _, value = raw_line.strip().partition(":")
        current[key.strip()] = value.strip()

    parsed = []
    for entry in regions:
        try:
            xy = entry.get("xy", "")
            size = entry.get("size", "")
            x_str, y_str = [part.strip() for part in xy.split(",")]
            w_str, h_str = [part.strip() for part in size.split(",")]
            parsed.append(
                (
                    entry["name"],
                    int(x_str),
                    int(y_str),
                    int(w_str),
                    int(h_str),
                    entry.get("rotate", "false").lower() == "true",
                )
            )
        except Exception:
            continue
    return parsed


def export_spine(bundle_path: Path, out_dir: Path, textures, text_assets) -> list[str]:
    """Export skeleton data, the full atlas sheet, and sliced region parts."""
    written: list[str] = []
    if not text_assets:
        return written

    spine_dir = out_dir / "spine"
    spine_dir.mkdir(parents=True, exist_ok=True)

    # The renderer needs the sheet under the exact filename referenced by the
    # atlas, so write every texture out using its own asset name.
    for tex in textures.values():
        image = decode_texture(tex)
        if image is None:
            continue
        result = save_image(image, spine_dir / f"{safe_name(tex.m_Name)}.png")
        if result:
            written.append(str(result))

    for name, raw in text_assets:
        target = spine_dir / safe_name(name)
        target.parent.mkdir(parents=True, exist_ok=True)
        try:
            target.write_bytes(raw)
            written.append(str(target))
        except Exception:
            pass

    for name, raw in text_assets:
        if not name.endswith(".atlas"):
            continue
        text = raw.decode("utf-8", "replace")
        regions = parse_atlas_regions(text)
        if not regions:
            continue
        image = None
        if textures:
            image = decode_texture(next(iter(textures.values())))
        if image is None:
            continue
        tex_w, tex_h = image.size
        parts_dir = spine_dir / (safe_name(name.rsplit(".", 1)[0]) + "_parts")
        for region_name, x, y, w, h, rotate in regions:
            if w <= 0 or h <= 0:
                continue
            if x < 0 or y < 0 or x + w > tex_w or y + h > tex_h:
                continue
            crop = image.crop((x, tex_h - y - h, x + w, tex_h - y))
            if rotate:
                crop = crop.rotate(-90, expand=True)
            result = save_image(crop, parts_dir / f"{safe_name(region_name)}.png")
            if result:
                written.append(str(result))
    return written


def process_bundle(job):
    """Export every usable image from one bundle. Never raises."""
    bundle_str, asset_root_str, out_root_str = job
    bundle_path = Path(bundle_str)
    asset_root = Path(asset_root_str)
    out_root = Path(out_root_str)

    try:
        rel = bundle_path.relative_to(asset_root)
    except ValueError:
        return []
    top = rel.parts[0] if rel.parts else ""
    parent_out = out_root / rel.parent

    try:
        textures, atlas_map, sprites, text_assets = collect_objects(bundle_path)
    except Exception:
        return []

    written: list[str] = []

    # 1. Paintings: fragments must be re-assembled with their mesh.
    if top in PAINTING_TOPS and textures:
        try:
            from azlassets.extractor import restore_painting
        except Exception:
            restore_painting = None
        for tex in textures.values():
            image = decode_texture(tex)
            if image is None:
                continue
            if restore_painting is not None:
                try:
                    image = restore_painting(image, bundle_path, tex.m_Name, True)
                except Exception:
                    pass
            result = save_image(image, parent_out / f"{safe_name(tex.m_Name)}.png")
            if result:
                written.append(str(result))
        if text_assets:
            written += export_spine(bundle_path, parent_out / bundle_path.name, textures, text_assets)
        return written

    # 2. Sprite atlas: slice the sheet into individual sprites.
    if atlas_map and sprites and textures:
        slot = parent_out / bundle_path.name
        for sprite in sprites:
            entry = atlas_map.get(getattr(sprite, "m_RenderDataKey", None))
            if entry is None:
                continue
            tex = textures.get(getattr(entry.texture, "m_PathID", None))
            if tex is None and len(textures) == 1:
                tex = next(iter(textures.values()))
            if tex is None:
                continue
            image = decode_texture(tex)
            if image is None:
                continue
            crop = slice_rect(image, entry.textureRect, *image.size)
            if crop is None:
                continue
            result = save_image(crop, slot / f"{safe_name(sprite.m_Name)}.png")
            if result:
                written.append(str(result))
        if written:
            if text_assets:
                written += export_spine(bundle_path, slot, textures, text_assets)
            return written

    # 3. Plain sprites carrying their own rect.
    if len(textures) == 1 and sprites:
        tex = next(iter(textures.values()))
        image = decode_texture(tex)
        if image is not None:
            tex_w, tex_h = image.size
            produced = []
            for sprite in sprites:
                render = getattr(sprite, "m_RD", None)
                if render is None:
                    continue
                crop = slice_rect(image, render.textureRect, tex_w, tex_h)
                if crop is None:
                    continue
                # A rect equal to the whole texture is just the full image.
                if crop.size == (tex_w, tex_h):
                    continue
                target = parent_out / bundle_path.name / f"{safe_name(sprite.m_Name)}.png"
                result = save_image(crop, target)
                if result:
                    produced.append(str(result))
            if produced:
                written += produced
                if text_assets:
                    written += export_spine(
                        bundle_path, parent_out / bundle_path.name, textures, text_assets
                    )
                return written
            result = save_image(image, parent_out / f"{safe_name(tex.m_Name)}.png")
            if result:
                written.append(str(result))

    # 4. Everything else: dump each texture as-is.
    elif textures:
        if len(textures) == 1:
            tex = next(iter(textures.values()))
            image = decode_texture(tex)
            if image is not None:
                result = save_image(image, parent_out / f"{safe_name(tex.m_Name)}.png")
                if result:
                    written.append(str(result))
        else:
            slot = parent_out / bundle_path.name
            for tex in textures.values():
                image = decode_texture(tex)
                if image is None:
                    continue
                result = save_image(image, slot / f"{safe_name(tex.m_Name)}.png")
                if result:
                    written.append(str(result))

    if text_assets:
        written += export_spine(bundle_path, parent_out / bundle_path.name, textures, text_assets)

    return written


def iter_bundles(asset_root: Path, include: list[str] | None):
    """Yield every bundle file under ``asset_root``, optionally filtered."""
    for path in sorted(asset_root.rglob("*")):
        if not path.is_file():
            continue
        if include:
            try:
                rel = path.relative_to(asset_root).as_posix()
            except ValueError:
                continue
            if not any(rel.startswith(prefix) for prefix in include):
                continue
        yield path


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Export Azur Lane Unity assets")
    parser.add_argument("--source", required=True, help="AssetBundles directory")
    parser.add_argument("--output", required=True, help="Output directory")
    parser.add_argument("--include", default="", help="Comma separated path prefixes")
    parser.add_argument("--workers", type=int, default=0, help="Worker processes")
    args = parser.parse_args(argv)

    asset_root = Path(args.source)
    out_root = Path(args.output)
    out_root.mkdir(parents=True, exist_ok=True)

    include = [item.strip() for item in args.include.split(",") if item.strip()] or None
    bundles = list(iter_bundles(asset_root, include))
    if not bundles:
        print("No bundles matched the filter.", flush=True)
        return 1

    workers = args.workers or max(2, (len(bundles) + 63) // 64)
    workers = min(workers, 8)
    print(f"Exporting {len(bundles)} bundles with {workers} workers", flush=True)

    jobs = [(str(path), str(asset_root), str(out_root)) for path in bundles]
    total_files = 0
    failed = 0
    done = 0

    with ProcessPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(process_bundle, job): job[0] for job in jobs}
        for future in as_completed(futures):
            done += 1
            try:
                produced = future.result()
                total_files += len(produced)
            except Exception:
                failed += 1
            if done % 200 == 0 or done == len(jobs):
                print(
                    f"  progress {done}/{len(jobs)} bundles, {total_files} images, {failed} failed",
                    flush=True,
                )

    print(f"Done. {total_files} images exported from {len(bundles)} bundles ({failed} failed).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
