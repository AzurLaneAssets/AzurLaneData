"""Fetch the generated Lua config tables for all five servers.

Source: AzurLaneTools/AzurLaneLuaScripts, which is refreshed on every patch.
The files are plain generated Lua tables, so `lua_tables.py` can read them
without a Lua runtime.
"""

from __future__ import annotations

import argparse
import time
import urllib.request
from pathlib import Path

BASE = "https://raw.githubusercontent.com/AzurLaneTools/AzurLaneLuaScripts/main"
CLIENTS = ("EN", "CN", "JP", "KR", "TW")
FILES = (
    "sharecfgdata/ship_data_statistics.lua",
    "sharecfgdata/ship_skin_template.lua",
    "sharecfgdata/equip_data_statistics.lua",
    "sharecfgdata/equip_data_template.lua",
    "sharecfg/skill_data_template.lua",
    "sharecfg/commander_data_template.lua",
    "sharecfg/commander_skill_template.lua",
    "sharecfg/commander_ability_template.lua",
    "sharecfg/commander_ability_group.lua",
)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="config_cache")
    parser.add_argument("--clients", default=",".join(CLIENTS))
    args = parser.parse_args()

    out = Path(args.out)
    for client in args.clients.split(","):
        target = out / client
        target.mkdir(parents=True, exist_ok=True)
        for rel in FILES:
            dest = target / Path(rel).name
            if dest.is_file() and dest.stat().st_size > 100:
                continue
            url = f"{BASE}/{client}/{rel}"
            for attempt in range(4):
                try:
                    req = urllib.request.Request(url, headers={"User-Agent": "azl-index-builder"})
                    data = urllib.request.urlopen(req, timeout=180).read()
                    if len(data) < 100:
                        raise ValueError("empty response")
                    dest.write_bytes(data)
                    break
                except Exception as error:  # noqa: BLE001
                    if attempt == 3:
                        print(f"FAILED {client}/{rel}: {error}")
                    else:
                        time.sleep(2 + attempt * 3)
            print(f"{client}/{Path(rel).name}: {dest.stat().st_size if dest.is_file() else 0} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
