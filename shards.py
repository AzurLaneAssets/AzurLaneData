"""Shard definitions for the Azur Lane asset pipeline.

A shard is a named group of AssetBundle top-level directories. Each CI job
processes exactly one shard, keeping disk usage inside the GitHub runner limit.
"""

from __future__ import annotations

# Directories that are shared across all servers (art, no text baked in).
# Painting reconstruction relies on painting/, paintings/, paintingface/ and
# must be downloaded together to resolve mesh dependencies.
SHARED_PAINTING = [
    "painting/",
    "paintings/",
    "paintingsother/",
    "paintingface/",
    "activitypainting/",
    "buildpainting/",
    "guildpainting/",
    "metapainting/",
    "shoppainting/",
    "feastpainting/",
    "commanderpainting/",
]

# BGM lives in cue/ as AudioClip objects, not Texture2D. azl's extractor skips
# them entirely, so this shard is handled by the UnityPy audio exporter.
SHARED_AUDIO = [
    "cue/",
]

# UI directories are localised per server. Split into several shards so a
# single runner never has to hold the full set at once.
UI_SHARDS: dict[str, list[str]] = {
    "ui-a": [
        "actgiftpackages/", "activitybanner/", "activitybossbuff/",
        "activitymedal/", "activityremaster/", "activityuitable/",
        "actremasterbg/", "actremastermapbtn/", "actremastermapbtn_mellow/",
        "aircrafticon/", "backyardtheme/", "battlescore/", "bg/",
        "boxprefab/", "buildingbg/", "bulletall/", "cardtowerselectships/",
        "catterystyle/", "challengebossinfo/", "chargeicon/", "chargo/",
        "cluepictures/", "clutter/", "collectionfileillustration/",
        "collectionfiletitle/", "combatuistyle/", "commanderhrz/",
        "commandericon/", "commanderrarity/", "commanderskillicon/",
        "commandertalenticon/", "commonbg/", "coreactivityuitable/",
        "crusingwindow/", "cryptolaliaship/", "dailylevelicon/",
    ],
    "ui-b": [
        "dorm3daccompany/", "dorm3dbanner/", "dorm3dcollection/",
        "dorm3dcucoloris/", "dorm3dicon/", "dorm3dins/", "dorm3dmemory/",
        "dorm3dphoto/", "dorm3dselect/", "dorm3dskinpart/", "dreamlandui/",
        "educateavatar/", "educatepicture/", "educatepolaroid/",
        "educateprops/", "educatesite/", "educatetarget/", "emblem/",
        "emoji/", "enemies/", "equips/", "eventtype/", "exploreobj/",
        "extra_page/", "feastchargift/", "feasticon/", "frame/",
        "furnitureicon/", "gallerypic/", "gamehallicon/", "guildboss/",
        "guildevent/", "guildmission/", "guildnode/", "helpbg/",
        "herohrzicon/", "holidayicon/", "icondesc/", "iconframe/",
        "islandphoto/", "jiujiuexpeditioncollectionicon/", "levelmap/",
    ],
    "ui-c": [
        "limitchallenge/", "linkbutton/", "linkbutton_mellow/",
        "livingareacover/", "loadingbg/", "loadingbg_hx/", "lotterybg/",
        "loveletterstyleatlas/", "mainuibanner/", "mangapic/", "medal/",
        "medalalbum/", "memoryicon/", "memorystoryline/", "metaship/",
        "musiccover/", "neweducateicon/", "newshipbg/", "ninjacityicon/",
        "plane/", "prints/", "props/", "qicon/", "roguecards/",
        "roguegifts/", "sculpturerole/", "shipdesignicon/", "shipmodels/",
        "shiprarity/", "shipyardicon/", "shopbanner/",
        "shopbanner_remaster/", "shrine2022/", "skillicon/", "spweapon/",
        "squareicon/", "storyicon/", "storypointicon/", "strategyicon/",
        "teccatchup/", "tecfateskillicon/", "technologyshipicon/",
        "thirdanniversaryjppage/", "towerclimbing/",
        "towerclimbingcollectionicon/", "voteships/", "world/",
        "worldhelpbg/", "xunzhang/", "islandachievement",
    ],
}

ALL_SHARDS: dict[str, list[str]] = {
    "shared-painting": SHARED_PAINTING,
    "shared-audio": SHARED_AUDIO,
    **UI_SHARDS,
}

# Client used as source for shared assets. CN is chosen for audio because its
# voice track is the superset (Japanese for all ships + Mandarin for Donghuang).
SHARED_CLIENT = "CN"

CLIENTS = ["EN", "CN", "JP", "KR", "TW"]
