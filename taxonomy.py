"""Controlled vocabulary for the Azur Lane asset catalogue.

Design rules (DAM / findability practice):

* one canonical term per concept -- no free-form tags;
* content type is a *small* controlled list (12 values), subject and source are
  independent facets, so one asset can be described along several axes;
* the directory tree answers "where did this come from", the catalogue answers
  "what is this" -- files are never moved just to satisfy a classification;
* every game-side top-level directory has exactly one declared home category.
  Unknown directories fall back to ``other`` and are reported, not guessed.
"""

from __future__ import annotations

# Facet 1: content type. Small, stable, mutually exclusive.
CATEGORIES: list[dict[str, str]] = [
    {"id": "painting", "name_zh": "立绘", "name_en": "Character paintings",
     "description": "舰娘与角色全身立绘，含按 mesh UV 还原的碎片"},
    {"id": "chibi", "name_zh": "Q 版小人", "name_en": "Chibi characters",
     "description": "战斗/界面中的 SD 角色，Spine 骨架 + 图集 + 站立姿势渲染"},
    {"id": "dynamic", "name_zh": "动态立绘", "name_en": "Dynamic illustrations",
     "description": "Spine / Live2D 动态角色演出"},
    {"id": "portrait", "name_zh": "头像与肖像", "name_en": "Portraits",
     "description": "舰娘头像、方形头像、横条头像、指挥喵头像"},
    {"id": "icon", "name_zh": "图标", "name_en": "Icons",
     "description": "装备、道具、技能、勋章、稀有度等功能性图标"},
    {"id": "ui", "name_zh": "界面图集", "name_en": "UI atlases",
     "description": "界面页面、按钮、边框、活动页，按 SpriteAtlas 切片"},
    {"id": "background", "name_zh": "背景", "name_en": "Backgrounds",
     "description": "加载、商店、活动、帮助等场景背景与横幅"},
    {"id": "scene", "name_zh": "场景与地图", "name_en": "Scenes and maps",
     "description": "关卡地图、大世界、战场元素、敌方单位"},
    {"id": "furniture", "name_zh": "家具与宿舍", "name_en": "Furniture and dorm",
     "description": "后宅 / 宿舍 3D、家具、宿舍主题与收藏"},
    {"id": "island", "name_zh": "岛屿", "name_en": "Island",
     "description": "岛屿玩法的场景、道具与照片"},
    {"id": "audio", "name_zh": "音频", "name_en": "Audio",
     "description": "BGM 与语音，CRI ACB → Ogg Vorbis"},
    {"id": "other", "name_zh": "其他", "name_en": "Other",
     "description": "预制体、字体、配置等无法归入上述类型的内容"},
]
CATEGORY_IDS = {c["id"] for c in CATEGORIES}

# Facet 2: subject. What the asset is about, orthogonal to content type.
SUBJECTS: list[dict[str, str]] = [
    {"id": "ship", "name_zh": "舰娘", "name_en": "Ship girls"},
    {"id": "equipment", "name_zh": "装备", "name_en": "Equipment"},
    {"id": "commander", "name_zh": "指挥喵", "name_en": "Meowfficer"},
    {"id": "furniture", "name_zh": "家具", "name_en": "Furniture"},
    {"id": "dorm", "name_zh": "宿舍/后宅", "name_en": "Dorm"},
    {"id": "island", "name_zh": "岛屿", "name_en": "Island"},
    {"id": "story", "name_zh": "剧情", "name_en": "Story"},
    {"id": "event", "name_zh": "活动", "name_en": "Event"},
    {"id": "map", "name_zh": "关卡地图", "name_en": "Maps"},
    {"id": "battle", "name_zh": "战斗", "name_en": "Battle"},
    {"id": "system", "name_zh": "系统界面", "name_en": "System UI"},
    {"id": "other", "name_zh": "其他", "name_en": "Other"},
]
SUBJECT_IDS = {s["id"] for s in SUBJECTS}

# Facet 3: source. ``shared`` means language-independent and taken from CN.
SOURCES: list[dict[str, str]] = [
    {"id": "shared", "name_zh": "跨服通用（CN 源）", "name_en": "Shared (CN)"},
    {"id": "EN", "name_zh": "国际服", "name_en": "EN"},
    {"id": "CN", "name_zh": "国服", "name_en": "CN"},
    {"id": "JP", "name_zh": "日服", "name_en": "JP"},
    {"id": "KR", "name_zh": "韩服", "name_en": "KR"},
    {"id": "TW", "name_zh": "台服", "name_en": "TW"},
]

# Facet 4: derivative relationship. Original game texture vs. something this
# pipeline produced from it (sliced sprite, mesh reconstruction, pose render).
DERIVATIONS: list[dict[str, str]] = [
    {"id": "source", "name_zh": "原始贴图", "name_en": "Source texture"},
    {"id": "sliced", "name_zh": "图集切片", "name_en": "Sliced sprite"},
    {"id": "reconstructed", "name_zh": "碎片还原", "name_en": "Mesh reconstructed"},
    {"id": "rendered", "name_zh": "姿势渲染", "name_en": "Rendered pose"},
    {"id": "decoded", "name_zh": "音频转码", "name_en": "Decoded audio"},
]

# Explicit declarations for every directory whose meaning is unambiguous.
# value = (category, subject, name_zh, name_en)
EXACT: dict[str, tuple[str, str, str, str]] = {
    "painting": ("painting", "ship", "舰娘立绘", "Ship paintings"),
    "paintings": ("painting", "ship", "舰娘立绘（备用）", "Ship paintings (alt)"),
    "paintingsother": ("painting", "ship", "其他立绘", "Other paintings"),
    "activitypainting": ("painting", "event", "活动立绘", "Event paintings"),
    "buildpainting": ("painting", "ship", "建造立绘", "Construction paintings"),
    "guildpainting": ("painting", "system", "舰队立绘", "Guild paintings"),
    "metapainting": ("painting", "ship", "META 舰立绘", "META ship paintings"),
    "shoppainting": ("painting", "system", "商店立绘", "Shop paintings"),
    "feastpainting": ("painting", "event", "宴会立绘", "Feast paintings"),
    "commanderpainting": ("painting", "commander", "指挥喵立绘", "Meowfficer paintings"),
    "paintingface": ("painting", "ship", "立绘表情差分", "Painting face variants"),
    "char": ("chibi", "ship", "Q 版战斗小人", "Chibi battle characters"),
    "dorm3dchar": ("chibi", "dorm", "宿舍 3D 小人", "Dorm 3D characters"),
    "feastchar": ("chibi", "event", "宴会小人", "Feast characters"),
    "changeskin": ("chibi", "ship", "换装小人", "Alternate skins"),
    "spineitem": ("dynamic", "system", "Spine 道具", "Spine items"),
    "spinepainting": ("dynamic", "ship", "动态立绘", "Dynamic ship paintings"),
    "live2d": ("dynamic", "ship", "Live2D 立绘", "Live2D paintings"),
    "shipyardicon": ("portrait", "ship", "舰娘半身像", "Ship portraits (216x288)"),
    "squareicon": ("portrait", "ship", "方形头像", "Square portraits"),
    "qicon": ("portrait", "ship", "小头像", "Small portraits"),
    "herohrzicon": ("portrait", "ship", "主界面横条头像", "Horizontal portraits"),
    "commandericon": ("portrait", "commander", "指挥喵头像", "Meowfficer portraits"),
    "commanderhrz": ("portrait", "commander", "指挥喵横条头像", "Meowfficer banners"),
    "commanderrarity": ("portrait", "commander", "指挥喵稀有度底", "Meowfficer rarity"),
    "commanderskillicon": ("icon", "commander", "指挥喵技能图标", "Meowfficer skills"),
    "commandertalenticon": ("icon", "commander", "指挥喵天赋图标", "Meowfficer talents"),
    "commanderpaintingface": ("painting", "commander", "指挥喵表情", "Meowfficer faces"),
    "catterystyle": ("ui", "commander", "指挥喵研究所界面", "Meowfficer lab UI"),
    "equips": ("icon", "equipment", "装备图标", "Equipment icons"),
    "spweapon": ("icon", "equipment", "特殊装备图标", "Special equipment icons"),
    "aircrafticon": ("icon", "equipment", "舰载机图标", "Aircraft icons"),
    "skillicon": ("icon", "ship", "技能图标", "Skill icons"),
    "item": ("icon", "system", "道具图标", "Item icons"),
    "props": ("icon", "system", "场景道具", "Prop icons"),
    "medal": ("icon", "system", "勋章", "Medals"),
    "activitymedal": ("icon", "event", "活动勋章", "Event medals"),
    "lovelettermedal": ("icon", "event", "情书勋章", "Love letter medals"),
    "medalalbum": ("icon", "system", "勋章册", "Medal album"),
    "xunzhang": ("icon", "system", "勋章（其他）", "Medals (alt)"),
    "shiprarity": ("icon", "ship", "稀有度底框", "Rarity frames"),
    "shipdesignicon": ("icon", "ship", "舰船图纸图标", "Ship blueprint icons"),
    "metaship": ("icon", "ship", "META 舰图标", "META ship icons"),
    "auctionicon": ("icon", "system", "拍卖行图标", "Auction icons"),
    "numbericon": ("icon", "system", "数字图标", "Number glyphs"),
    "strategyicon": ("icon", "system", "战术图标", "Strategy icons"),
    "tecfateskillicon": ("icon", "system", "科技技能图标", "Tech skill icons"),
    "technologyshipicon": ("icon", "ship", "科技舰图标", "Technology ship icons"),
    "educateprops": ("icon", "system", "学院道具", "Training props"),
    "gamehallicon": ("icon", "system", "游戏大厅图标", "Game hall icons"),
    "holidayicon": ("icon", "event", "节日图标", "Holiday icons"),
    "icondesc": ("icon", "system", "图标说明", "Icon descriptions"),
    "ui": ("ui", "system", "界面图集（按页切片）", "UI atlases by page"),
    "activityuitable": ("ui", "event", "活动界面", "Event UI"),
    "coreactivityuitable": ("ui", "event", "核心活动界面", "Core event UI"),
    "extra_page": ("ui", "system", "附加页面", "Extra pages"),
    "dailyui": ("ui", "system", "日常界面", "Daily UI"),
    "dreamlandui": ("ui", "event", "梦境界面", "Dreamland UI"),
    "linkbutton": ("ui", "system", "链接按钮", "Link buttons"),
    "linkbutton_mellow": ("ui", "system", "链接按钮（柔和版）", "Link buttons (mellow)"),
    "iconframe": ("ui", "system", "头像框", "Avatar frames"),
    "iconframe4display": ("ui", "system", "头像框展示", "Avatar frame previews"),
    "chatframe": ("ui", "system", "聊天气泡", "Chat frames"),
    "chatframe4display": ("ui", "system", "聊天气泡展示", "Chat frame previews"),
    "emoji": ("ui", "system", "表情", "Emoji"),
    "storyicon": ("ui", "story", "剧情图标", "Story icons"),
    "storypointicon": ("ui", "story", "剧情节点图标", "Story node icons"),
    "storymap": ("scene", "story", "剧情地图", "Story maps"),
    "memoryicon": ("ui", "story", "回忆图标", "Memory icons"),
    "memorystoryline": ("ui", "story", "回忆剧情", "Memory storylines"),
    "musiccover": ("ui", "system", "音乐封面", "Music covers"),
    "eventtype": ("ui", "event", "活动类型图标", "Event type icons"),
    "collectionfiletitle": ("ui", "system", "收藏册标题", "Collection titles"),
    "collectionfileillustration": ("ui", "system", "收藏册插画", "Collection illustrations"),
    "bg": ("background", "system", "通用背景", "Backgrounds"),
    "commonbg": ("background", "system", "公共背景", "Common backgrounds"),
    "helpbg": ("background", "system", "帮助背景", "Help backgrounds"),
    "loadingbg": ("background", "system", "加载背景", "Loading backgrounds"),
    "loadingbg_hx": ("background", "system", "加载背景（限定）", "Event loading backgrounds"),
    "newloading": ("background", "system", "新版加载图", "New loading screens"),
    "newshipbg": ("background", "ship", "新船背景", "New ship backgrounds"),
    "backyardbg": ("background", "dorm", "后宅背景", "Backyard backgrounds"),
    "buildingbg": ("background", "system", "建造背景", "Construction backgrounds"),
    "actremasterbg": ("background", "event", "复刻活动背景", "Remaster backgrounds"),
    "worldhelpbg": ("background", "map", "大世界帮助背景", "World help backgrounds"),
    "lotterybg": ("background", "event", "抽奖背景", "Lottery backgrounds"),
    "shopbanner": ("background", "system", "商店横幅", "Shop banners"),
    "shopbanner_text": ("background", "system", "商店横幅文字", "Shop banner text"),
    "shopbanner_remaster": ("background", "event", "复刻商店横幅", "Remaster shop banners"),
    "mainuibanner": ("background", "system", "主界面横幅", "Main UI banners"),
    "activitybanner": ("background", "event", "活动横幅", "Event banners"),
    "dorm3dbanner": ("background", "dorm", "宿舍 3D 横幅", "Dorm 3D banners"),
    "livingareacover": ("background", "dorm", "生活区封面", "Living area covers"),
    "map": ("scene", "map", "关卡地图", "Level maps"),
    "mapres": ("scene", "map", "地图资源", "Map assets"),
    "chapter": ("scene", "story", "章节插画", "Chapter illustrations"),
    "levelmap": ("scene", "map", "关卡地图（局部）", "Level map tiles"),
    "leveluiview": ("ui", "system", "关卡界面", "Level UI"),
    "world": ("scene", "map", "大世界", "World map"),
    "worldmap3d": ("scene", "map", "3D 大世界", "3D world map"),
    "model": ("scene", "map", "地图模型贴图", "Map model textures"),
    "scenes": ("scene", "map", "场景", "Scenes"),
    "enemies": ("scene", "battle", "敌方单位", "Enemy units"),
    "bullet": ("scene", "battle", "弹幕", "Bullets"),
    "bulletall": ("scene", "battle", "弹幕贴图", "Bullet textures"),
    "exploreobj": ("scene", "map", "探索物件", "Exploration objects"),
    "pileaim": ("scene", "battle", "瞄准标记", "Aim markers"),
    "plane": ("scene", "battle", "飞机", "Aircraft"),
    "battlescore": ("ui", "battle", "战斗结算", "Battle results"),
    "battleresultitems": ("ui", "battle", "战斗结算道具", "Battle result items"),
    "combatuistyle": ("ui", "battle", "战斗 UI 风格", "Combat UI styles"),
    "furnitureicon": ("furniture", "furniture", "家具图标", "Furniture icons"),
    "furnitrues": ("furniture", "furniture", "家具贴图", "Furniture textures"),
    "furniture": ("furniture", "furniture", "家具", "Furniture"),
    "furnitures": ("furniture", "furniture", "家具（备用）", "Furniture (alt)"),
    "sfurniture": ("furniture", "dorm", "宿舍动态家具", "Dorm animated furniture"),
    "dorm3d": ("furniture", "dorm", "宿舍 3D", "Dorm 3D"),
    "dorm3dcollection": ("furniture", "dorm", "宿舍收藏", "Dorm collection"),
    "dorm3dselect": ("furniture", "dorm", "宿舍选择界面", "Dorm selection UI"),
    "dorm3dphoto": ("furniture", "dorm", "宿舍照片", "Dorm photos"),
    "dorm3dskinpart": ("furniture", "dorm", "宿舍皮肤部件", "Dorm skin parts"),
    "dorm3dins": ("furniture", "dorm", "宿舍内景", "Dorm interiors"),
    "dorm3daccompany": ("furniture", "dorm", "宿舍陪伴", "Dorm companion"),
    "dorm3dmemory": ("furniture", "dorm", "宿舍回忆", "Dorm memories"),
    "dorm3dcucoloris": ("furniture", "dorm", "宿舍涂色", "Dorm colouring"),
    "dorm3dholylight": ("furniture", "dorm", "宿舍光效", "Dorm lighting"),
    "dorm3dicon": ("icon", "dorm", "宿舍图标", "Dorm icons"),
    "backyardtheme": ("furniture", "dorm", "后宅主题", "Backyard themes"),
    "clutter": ("furniture", "dorm", "宿舍摆件", "Dorm clutter"),
    "island": ("island", "island", "岛屿场景", "Island scenes"),
    "islandphoto": ("island", "island", "岛屿照片", "Island photos"),
    "artresource": ("other", "system", "原始美术资源", "Raw art resources"),
    "effect": ("other", "battle", "特效", "Effects"),
    "font": ("other", "system", "字体", "Fonts"),
    "cue": ("audio", "system", "BGM 与语音", "BGM and voice"),
    "shipmodels": ("scene", "ship", "舰船模型贴图", "Ship model textures"),
    "neweducateicon": ("icon", "system", "新版学院图标", "New training icons"),
    "neweducatecommonbg": ("background", "system", "新版学院背景", "New training backgrounds"),
    "limitchallenge": ("ui", "event", "限定挑战", "Limited challenges"),
    "teccatchup": ("ui", "system", "科技追赶", "Tech catch-up"),
    "cryptolaliaship": ("painting", "ship", "节奏游戏舰娘图", "Rhythm-game ship art"),
    "cluepictures": ("ui", "event", "线索图片", "Clue pictures"),
    "sculpturerole": ("chibi", "ship", "雕像角色", "Statue characters"),
    "emblem": ("icon", "system", "徽章", "Emblems"),
    "clouds": ("background", "system", "云层贴图", "Cloud textures"),
    "independenttex": ("other", "system", "独立贴图", "Standalone textures"),
    "feastchargift": ("ui", "event", "宴会礼物", "Feast gifts"),
    "feasticon": ("icon", "event", "宴会图标", "Feast icons"),
    "thirdanniversaryjppage": ("ui", "event", "三周年页面", "Third anniversary page"),
    "haixiao_3_doa": ("other", "event", "联动活动贴图", "Collaboration textures"),
}

# Ordered prefix rules for families. First match wins; explicit entries above
# always take priority.
PREFIX_RULES: list[tuple[str, tuple[str, str, str, str]]] = [
    ("dorm3d", ("furniture", "dorm", "宿舍 3D 资源", "Dorm 3D assets")),
    ("educate", ("ui", "system", "学院/养成界面", "Training system UI")),
    ("guild", ("ui", "system", "大舰队界面", "Guild UI")),
    ("rogue", ("ui", "event", "肉鸽玩法", "Roguelike mode")),
    ("towerclimbing", ("ui", "event", "爬塔玩法", "Tower climbing")),
    ("activity", ("ui", "event", "活动资源", "Event assets")),
    ("loveletter", ("ui", "event", "情书活动", "Love letter event")),
    ("actgift", ("ui", "event", "活动礼包", "Event gift packs")),
    ("actremaster", ("ui", "event", "活动复刻", "Event remaster")),
    ("shrine", ("ui", "event", "神社活动", "Shrine event")),
    ("crusing", ("scene", "map", "巡航玩法", "Cruising mode")),
    ("fushunadventure", ("ui", "event", "福顺冒险", "Fushun adventure")),
    ("beachguard", ("ui", "event", "海滩守卫活动", "Beach guard event")),
    ("ninjacity", ("ui", "event", "忍者之城活动", "Ninja city event")),
    ("jiujiuexpedition", ("ui", "event", "久久远征", "Expedition event")),
    ("metaworld", ("scene", "map", "META 世界", "META world")),
    ("chargeicon", ("icon", "system", "体力图标", "Charge icons")),
    ("memoryicon", ("ui", "story", "回忆图标", "Memory icons")),
    ("medal", ("icon", "system", "勋章", "Medals")),
    ("extra", ("ui", "system", "附加资源", "Extra assets")),
    ("template", ("other", "system", "模板", "Templates")),
    ("prints", ("other", "system", "印刷品", "Prints")),
    ("novel", ("ui", "story", "小说", "Novel")),
    ("world", ("scene", "map", "大世界", "World map")),
    ("story", ("ui", "story", "剧情资源", "Story assets")),
    ("memory", ("ui", "story", "回忆资源", "Memory assets")),
    ("limited", ("ui", "event", "限定挑战", "Limited challenge")),
    ("puzz", ("ui", "event", "拼图活动", "Puzzle event")),
    ("cardtower", ("ui", "event", "卡牌塔活动", "Card tower event")),
    ("vote", ("ui", "event", "投票活动", "Voting event")),
    ("challengeboss", ("scene", "battle", "挑战 BOSS", "Challenge bosses")),
    ("guildboss", ("scene", "battle", "舰队 BOSS", "Guild bosses")),
    ("guildevent", ("ui", "event", "舰队活动", "Guild events")),
    ("guildmission", ("ui", "system", "舰队任务", "Guild missions")),
    ("guildnode", ("ui", "system", "舰队节点", "Guild nodes")),
    ("chargo", ("ui", "ship", "角色资源", "Character resources")),
    ("commander", ("portrait", "commander", "指挥喵", "Meowfficer")),
    ("cattery", ("ui", "commander", "指挥喵界面", "Meowfficer UI")),
    ("equip", ("icon", "equipment", "装备图标", "Equipment icons")),
    ("skill", ("icon", "ship", "技能图标", "Skill icons")),
    ("icon", ("icon", "system", "图标", "Icons")),
    ("frame", ("ui", "system", "边框", "Frames")),
    ("boxprefab", ("icon", "system", "补给箱", "Supply boxes")),
    ("orb", ("ui", "battle", "轨道/特效", "Orbit effects")),
    ("act", ("ui", "event", "活动", "Event")),
]


def classify(directory: str) -> dict[str, str]:
    """Return the canonical facets for one game-side top-level directory."""
    top = directory.strip("/").split("/")[0]
    hit = EXACT.get(top)
    if hit is None:
        lowered = top.lower()
        for prefix, value in PREFIX_RULES:
            if lowered.startswith(prefix):
                hit = value
                break
    if hit is None:
        # Deterministic fallback: a readable label, and an honest "other" tag.
        hit = ("other", "other", top, top)
    category, subject, name_zh, name_en = hit
    if category not in CATEGORY_IDS:
        category = "other"
    if subject not in SUBJECT_IDS:
        subject = "other"
    return {
        "directory": top,
        "content_type": category,
        "subject": subject,
        "name_zh": name_zh,
        "name_en": name_en,
        "declared": "yes" if top in EXACT or any(top.lower().startswith(p) for p, _ in PREFIX_RULES) else "fallback",
    }


def category_names() -> dict[str, dict[str, str]]:
    return {c["id"]: c for c in CATEGORIES}


def subject_names() -> dict[str, dict[str, str]]:
    return {s["id"]: s for s in SUBJECTS}
