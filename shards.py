"""Shard definitions for the Azur Lane asset pipeline.

A shard is a named group of AssetBundle top-level directories. Each CI job
processes exactly one shard, keeping disk usage inside the GitHub runner limit.

Directory names come from the live ``hashes.csv`` served by the game CDN.
There are 208 top-level directories in total; the original 139-entry azl
whitelist covered 135 of them, so the groups below add every missing one.

``tags`` decides which run mode picks a shard up:

* ``core``  - the original coverage, already uploaded once
* ``patch`` - directories that were never downloaded
* ``audio`` - encrypted bundles that need the extra decoder step
"""

from __future__ import annotations

# Paintings are fragments that must be re-assembled through their mesh data.
# These are shared across servers, so one run on the CN client is enough.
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

# Chibi (Q-version) skeletons. Each bundle holds a Spine skeleton plus its
# atlas sheet, rendered to a single PNG at the setup pose.
SHARED_CHAR = [
    "char/",
    "dorm3dchar/",
    "feastchar/",
    "changeskin/",
    "spineitem/",
]

# Dynamic ship paintings, also Spine based but far heavier per bundle.
SHARED_SPINE_PAINTING = [
    "spinepainting/",
]

# Dorm 3D scene assets.
SHARED_DORM = [
    "dorm3d/",
]

# Island (base building) scene assets.
SHARED_ISLAND = [
    "island/",
]

# Loose art: source material, atlases, effects, 3D models, Live2D.
SHARED_ART = [
    "originsource/",
    "artresource/",
    "effect/",
    "atlas/",
    "live2d/",
    "bullet/",
    "bulletall/",
    "haixiao_3_doa/",
    "model/",
    "prefab/",
    "scenes/",
]

# Small leftovers: config tables, fonts, shaders and misc singletons.
SHARED_MISC = [
    "sharecfgdata/",
    "font/",
    "template/",
    "hybridclr/",
    "three3dquaitysettings/",
    "independenttex/",
    "buildin_material/",
    "universalrenderpipeline/",
    "painting_filte/",
    "live2dmask/",
    "worldmap3d/",
    "mapres/",
    "storymap/",
    "crusingmap/",
    "backyardbg/",
    "clouds/",
    "orbit/",
    "fushunadventure/",
    "guideitem/",
    "battleresultitems/",
]

# BGM and voice live in cue/ as CRI ACB containers, not Unity bundles.
SHARED_AUDIO = [
    "cue/",
]

# Story art and a few leftovers that no whitelist reached. ``mangapic`` and
# ``gallerypic`` are deliberately absent: those already land under
# ``ui/<CLIENT>/`` (the pages are translated per server, so they are not shared).
SHARED_GALLERY = [
    "story/",
    "dorm3dholylight/",
    "loveletterstyle/",
]

# UI directories are localised per server. Split into several shards so a
# single runner never has to hold the full set at once.
UI_SHARDS: dict[str, list[str]] = {
    "ui-a": [
        "actgiftpackages/", "activitybanner/", "activitybossbuff/",
        "activitymedal/", "activityremaster/", "activityuitable/",
        "actremasterbg/", "actremastermapbtn/", "actremastermapbtn_mellow/",
        "aircrafticon/", "backyardtheme/", "battlescore/", "bg/",
        "boxprefab/", "buildingbg/", "cardtowerselectships/",
        "catterystyle/", "challengebossinfo/", "chargeicon/", "chargo/",
        "cluepictures/", "clutter/", "collectionfileillustration/",
        "collectionfiletitle/", "combatuistyle/", "commanderhrz/",
        "commandericon/", "commanderrarity/", "commanderskillicon/",
        "commandertalenticon/", "commonbg/", "coreactivityuitable/",
        "crusingwindow/",
    ],
    "ui-b": [
        "dorm3daccompany/", "dorm3dbanner/", "dorm3dcollection/",
        "dorm3dcucoloris/", "dorm3dicon/", "dorm3dins/", "dorm3dmemory/",
        "dorm3dphoto/", "dorm3dselect/", "dorm3dskinpart/", "dreamlandui/",
        "educateavatar/", "educatepicture/", "educatepolaroid/",
        "educateprops/", "educatesite/", "educatetarget/", "emblem/",
        "emoji/", "enemies/", "equips/", "eventtype/", "exploreobj/",
        "extra_page/", "feastchargift/", "feasticon/", "frame/",
        "furnitureicon/", "gamehallicon/", "guildboss/",
        "guildevent/", "guildmission/", "guildnode/", "helpbg/",
    ],
    "ui-c": [
        "herohrzicon/", "holidayicon/", "icondesc/", "iconframe/",
        "islandphoto/", "jiujiuexpeditioncollectionicon/", "levelmap/",
        "limitchallenge/", "linkbutton/", "linkbutton_mellow/",
        "livingareacover/", "loadingbg/", "loadingbg_hx/", "lotterybg/",
        "loveletterstyleatlas/", "mainuibanner/", "medal/",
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
        "worldhelpbg/", "xunzhang/", "cryptolaliaship/",
    ],
}

# The bare ``ui/`` directory holds activity pages and sprite atlases that the
# per-directory whitelist never reached. This is the single biggest gap.
UI_EXTRA = [
    "ui/",
]

# Items, chapters, maps and furniture.
WORLD_A = [
    "item/",
    "chapter/",
    "map/",
    "furnitrues/",
    "furnitures/",
    "furniture/",
    "sfurniture/",
]

# Small per-client icons and frames.
WORLD_B = [
    "auctionicon/",
    "chatframe/",
    "chatframe4display/",
    "iconframe4display/",
    "numbericon/",
    "leveluiview/",
    "dailyui/",
    "hideseekui/",
    "stacks/",
    "pileaim/",
    "puzzla/",
    "cryptolalia/",
    "loveletteranim/",
    "lovelettermedal/",
    "feastpuzzle/",
    "beachguardgameassets/",
    "newloading/",
    "metaworldboss/",
    "neweducatecommonbg/",
    "educateanim/",
    "shopbanner_text/",
    "extra/",
    "splitpack/",
    "dormtaskpage/",
    "dormtasktwopage/",
]


def build_shards() -> list[dict]:
    """Return every shard with its client, output path and tags."""
    shards: list[dict] = []

    shared_groups = [
        ("shared-painting", SHARED_PAINTING, "shared/painting", ["core"]),
        ("shared-char", SHARED_CHAR, "shared/char", ["patch"]),
        ("shared-spinepainting", SHARED_SPINE_PAINTING, "shared/spinepainting", ["patch"]),
        ("shared-dorm", SHARED_DORM, "shared/dorm", ["patch"]),
        ("shared-island", SHARED_ISLAND, "shared/island", ["patch"]),
        ("shared-art", SHARED_ART, "shared/art", ["patch"]),
        ("shared-misc", SHARED_MISC, "shared/misc", ["patch"]),
        ("shared-audio", SHARED_AUDIO, "shared/audio", ["audio"]),
        ("shared-gallery", SHARED_GALLERY, "shared/gallery", ["patch"]),
    ]
    for name, dirs, out, tags in shared_groups:
        shards.append(
            {"shard": name, "client": "CN", "dirs": dirs, "out": out, "tags": tags}
        )

    for name, dirs in UI_SHARDS.items():
        for client in ["EN", "CN", "JP", "KR", "TW"]:
            shards.append(
                {
                    "shard": name,
                    "client": client,
                    "dirs": dirs,
                    "out": f"ui/{client}",
                    "tags": ["core"],
                }
            )

    for client in ["EN", "CN", "JP", "KR", "TW"]:
        shards.append(
            {
                "shard": "ui-extra",
                "client": client,
                "dirs": UI_EXTRA,
                "out": f"ui/{client}",
                "tags": ["patch"],
            }
        )
        shards.append(
            {
                "shard": "world-a",
                "client": client,
                "dirs": WORLD_A,
                "out": f"world/{client}",
                "tags": ["patch"],
            }
        )
        shards.append(
            {
                "shard": "world-b",
                "client": client,
                "dirs": WORLD_B,
                "out": f"world/{client}",
                "tags": ["patch"],
            }
        )

    return shards


ALL_SHARDS = build_shards()

# Client used as source for shared assets. CN is chosen for audio because its
# voice track is the superset (Japanese for all ships + Mandarin for Donghuang).
SHARED_CLIENT = "CN"

CLIENTS = ["EN", "CN", "JP", "KR", "TW"]
