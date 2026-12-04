"""Minimal parser for Azur Lane's generated Lua config tables.

The upstream `AzurLaneLuaScripts` repo publishes files shaped like::

    _G.pg.base.ship_data_statistics[100001] = {
        name = "Universal Bulin",
        star = 4,
        attrs = { 100, 10, ... },
    }

Only top-level scalar fields are needed for the entity indexes; nested tables
are consumed and skipped so they never leak into the parsed record.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

RECORD = re.compile(
    r"(?:_G\.)?pg\.base\.([A-Za-z0-9_]+)\[([^\]]+)\]\s*=\s*\{",
    re.MULTILINE,
)
FIELD = re.compile(r"^\s*(\w+)\s*=\s*(.*)$", re.MULTILINE)


def _matching_brace(text: str, start: int) -> int:
    """Index just past the brace matching ``text[start] == '{'``."""
    depth = 0
    quote = ""
    escaped = False
    i = start
    while i < len(text):
        ch = text[i]
        if quote:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == quote:
                quote = ""
        elif ch in ('"', "'"):
            quote = ch
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    raise ValueError("unbalanced brace in Lua table")


def _scalar(raw: str):
    raw = raw.strip().rstrip(",").strip()
    if raw.startswith("{") or raw.startswith("function"):
        return None
    if raw.startswith('"') or raw.startswith("'"):
        try:
            return ast.literal_eval(raw)
        except (ValueError, SyntaxError):
            return raw.strip('"\'')
    if raw in ("true", "false"):
        return raw == "true"
    if raw.startswith("nil"):
        return None
    try:
        return int(raw)
    except ValueError:
        pass
    try:
        return float(raw)
    except ValueError:
        return raw


def parse_file(path: Path) -> dict[str, dict[str, object]]:
    text = path.read_text(encoding="utf-8", errors="replace")
    result: dict[str, dict[str, object]] = {}
    for match in RECORD.finditer(text):
        table = match.group(1)
        key = match.group(2).strip().strip('"\'')
        end = _matching_brace(text, match.end() - 1)
        body = text[match.end() : end - 1]
        record: dict[str, object] = {}
        for field in FIELD.finditer(body):
            name, raw = field.group(1), field.group(2)
            if name not in record:
                record[name] = _scalar(raw)
        result[key] = record
    return result


def parse_many(paths: list[Path]) -> dict[str, dict[str, object]]:
    merged: dict[str, dict[str, object]] = {}
    for path in paths:
        if path.is_file():
            merged.update(parse_file(path))
    return merged
