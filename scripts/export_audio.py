"""Extract audio from ``cue/`` bundles.

Those bundles are not Unity assets at all. Each one is a CRI **ACB** (Atom Cue
Bank): a single ``@UTF`` table with an embedded ``AFS2``/AWB section holding
HCA-compressed wave data. UnityPy finds nothing inside them, which is why the
old AudioClip-based exporter always produced zero files.

``vgmstream-cli`` reads ACB directly, reports ``stream count`` and gives every
stream a name, so one bundle can expand into hundreds of tracks. It picks the
container by file extension, and the game names these files ``*.b``, so each
bundle is exposed through a temporary ``*.acb`` symlink first.

Decoded PCM is piped through ffmpeg into Ogg Vorbis to keep the dataset small.
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

VGMSTREAM = os.environ.get("VGMSTREAM_CLI", "vgmstream-cli")
FFMPEG = os.environ.get("FFMPEG", "ffmpeg")

_UNSAFE = re.compile(r'[\\/:*?"<>|\x00-\x1f]')
_DIAGNOSED = False


def safe_name(name: str, fallback: str) -> str:
    """Turn a stream name into a portable file stem."""
    cleaned = _UNSAFE.sub("_", name).strip(" .")
    cleaned = re.sub(r"\s+", " ", cleaned)
    if not cleaned:
        cleaned = fallback
    return cleaned[:80]


def preflight() -> bool:
    """Make sure both external tools actually run, not just exist."""
    for tool in (VGMSTREAM, FFMPEG):
        if not shutil.which(tool) and not Path(tool).is_file():
            print(f"ERROR: {tool} is not available on PATH")
            return False
    result = subprocess.run([VGMSTREAM], capture_output=True, text=True, errors="replace", timeout=60)
    if "vgmstream" not in (result.stdout + result.stderr).lower():
        print("ERROR: vgmstream-cli did not run properly")
        print(result.stdout[:600])
        print(result.stderr[:600])
        return False
    return True


def diagnose(probe_path: Path) -> None:
    """Print the first vgmstream failure verbatim so CI shows the real reason."""
    global _DIAGNOSED
    if _DIAGNOSED:
        return
    _DIAGNOSED = True
    result = subprocess.run(
        [VGMSTREAM, "-m", str(probe_path)], capture_output=True, text=True, errors="replace"
    )
    print(f"DIAGNOSTIC vgmstream on {probe_path.name}: rc={result.returncode}")
    print("  stdout:", result.stdout.strip()[:400])
    print("  stderr:", result.stderr.strip()[:400])


def probe(probe_path: Path) -> tuple[int, str]:
    """Return ``(stream_count, first stream name)`` for one bundle."""
    try:
        result = subprocess.run(
            [VGMSTREAM, "-m", str(probe_path)],
            capture_output=True,
            text=True,
            errors="replace",
            timeout=120,
        )
    except Exception:  # noqa: BLE001
        return 0, ""
    if result.returncode != 0 and not result.stdout.strip():
        diagnose(probe_path)
        return 0, ""

    count = 1
    name = ""
    for line in result.stdout.splitlines():
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        key = key.strip().lower()
        value = value.strip()
        if key == "stream count":
            try:
                count = max(1, int(value))
            except ValueError:
                count = 1
        elif key == "stream name":
            name = value
    return count, name


def decode_stream(
    probe_path: Path, index: int, staging: Path, target_dir: Path
) -> int:
    """Decode one stream to ogg. Returns the number of files written."""
    wav = staging / f"{index}.wav"
    result = subprocess.run(
        [VGMSTREAM, "-s", str(index), "-o", str(wav), str(probe_path)],
        capture_output=True,
        text=True,
        errors="replace",
        timeout=300,
    )
    if not wav.is_file() or wav.stat().st_size <= 44:
        return 0

    name = ""
    for line in result.stdout.splitlines():
        if line.lower().startswith("stream name:"):
            name = line.split(":", 1)[1].strip()
            break

    stem = safe_name(name, f"stream{index:03d}")
    target = target_dir / f"{stem}.ogg"
    if target.exists():
        target = target_dir / f"{stem}__{index:03d}.ogg"

    converted = subprocess.run(
        [FFMPEG, "-v", "error", "-y", "-i", str(wav), "-c:a", "libvorbis", "-q:a", "4", str(target)],
        capture_output=True,
        text=True,
        errors="replace",
    )
    wav.unlink(missing_ok=True)
    if converted.returncode != 0 or not target.is_file():
        return 0
    return 1


def export_bundle(
    bundle: Path,
    probe_path: Path,
    source_root: Path,
    out_root: Path,
    count: int,
    threads: int,
) -> int:
    """Export every stream of one bundle in parallel."""
    target_dir = out_root / bundle.relative_to(source_root).parent / bundle.stem
    target_dir.mkdir(parents=True, exist_ok=True)
    written = 0
    with tempfile.TemporaryDirectory() as scratch:
        staging = Path(scratch)
        with ThreadPoolExecutor(max_workers=threads) as pool:
            futures = [
                pool.submit(decode_stream, probe_path, index, staging, target_dir)
                for index in range(1, count + 1)
            ]
            for future in futures:
                try:
                    written += future.result()
                except Exception:  # noqa: BLE001
                    pass
    if written == 0:
        try:
            target_dir.rmdir()
        except OSError:
            pass
    return written


def expose(bundles: list[Path], scratch_root: Path) -> list[tuple[Path, Path]]:
    """Pair every bundle with a temporary ``*.acb`` alias vgmstream will accept."""
    pairs: list[tuple[Path, Path]] = []
    for index, bundle in enumerate(bundles):
        alias = scratch_root / f"{index:05d}.acb"
        try:
            os.symlink(bundle.resolve(), alias)
        except OSError:
            shutil.copy2(bundle, alias)
        pairs.append((bundle, alias))
    return pairs


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", required=True, help="AssetBundles directory")
    parser.add_argument("--output", required=True, help="output directory")
    parser.add_argument("--workers", type=int, default=8, help="bundles processed in parallel")
    parser.add_argument("--stream-threads", type=int, default=4, help="streams per bundle in parallel")
    args = parser.parse_args()

    if not preflight():
        return 2

    source = Path(args.source)
    out_root = Path(args.output)
    out_root.mkdir(parents=True, exist_ok=True)

    bundles = sorted(p for p in source.rglob("*") if p.is_file())
    if not bundles:
        print("no bundles to export")
        return 1
    print(f"probing {len(bundles)} bundles", flush=True)

    scratch_root = Path(tempfile.mkdtemp(prefix="acb-alias-"))
    try:
        pairs = expose(bundles, scratch_root)

        plan: list[tuple[Path, Path, int]] = []
        with ThreadPoolExecutor(max_workers=16) as pool:
            counts = list(pool.map(lambda pair: probe(pair[1]), pairs))
        for (bundle, alias), (count, _first) in zip(pairs, counts):
            if count > 0:
                plan.append((bundle, alias, count))

        unreadable = len(bundles) - len(plan)
        if unreadable:
            print(f"WARN: {unreadable} bundles were not recognised by vgmstream", flush=True)

        total_streams = sum(count for _, _, count in plan)
        multi = sum(1 for _, _, count in plan if count > 1)
        print(f"{total_streams} streams across {len(plan)} bundles ({multi} multi-stream)", flush=True)

        written = 0
        done = 0
        with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
            futures = [
                pool.submit(
                    export_bundle, bundle, alias, source, out_root, count, args.stream_threads
                )
                for bundle, alias, count in plan
            ]
            for future in futures:
                done += 1
                try:
                    written += future.result()
                except Exception:  # noqa: BLE001
                    pass
                if done % 200 == 0:
                    print(f"  progress {done}/{len(futures)} bundles, {written} tracks", flush=True)

        print(f"exported {written} audio tracks from {len(plan)} bundles to {out_root}")
    finally:
        shutil.rmtree(scratch_root, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
