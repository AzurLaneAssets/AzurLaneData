# 实体索引

按游戏实体组织的 JSON，字段与 Fernando2603/AzurLane 保持一致，
所有资源直链改为本数据集，舰娘和装备、技能、指挥喵均带五服名字。

| 文件 | 条目 | 内容 |
|---|---:|---|
| [`ship_names.json`](ship_names.json) | 930 | 舰娘编号 → 五服名字（EN/CN/JP/KR/TW） |
| [`bgm.json`](bgm.json) | 590 | BGM 元数据：标题、时长、码率、直链 |
| [`bgm_link.json`](bgm_link.json) | 581 | BGM 名 → 音频直链 |
| [`equipment.json`](equipment.json) | 937 | 装备：名字、描述、稀有度、属性、技能、图标 |
| [`equipment_icon.json`](equipment_icon.json) | 937 | 装备 ID → 图标直链 |
| [`equipment_skill.json`](equipment_skill.json) | 190 | 装备技能：名字与描述 |
| [`meowfficer.json`](meowfficer.json) | 36 | 指挥喵：名字、属性、技能、立绘 |
| [`meowfficer_list.json`](meowfficer_list.json) | 36 | 指挥喵数组版 |
| [`meowfficer_talent.json`](meowfficer_talent.json) | 171 | 指挥喵天赋：名字、效果、图标 |
| [`meowfficer_talent_list.json`](meowfficer_talent_list.json) | 171 | 指挥喵天赋数组版 |
| [`ship_skin.json`](ship_skin.json) | 900 | 舰娘 → 全部皮肤（含五服名字、立绘、Q版） |
| [`ship_skin_list.json`](ship_skin_list.json) | 900 | 舰娘皮肤数组版 |
| [`skill.json`](skill.json) | 2,925 | 技能：名字、描述、图标、五服名字 |
| [`skill_icon.json`](skill_icon.json) | 1,561 | 技能 ID → 图标直链 |
| [`skin.json`](skin.json) | 2,878 | 皮肤 ID → 立绘、横幅、Q版、图标直链 |
| [`skin_list.json`](skin_list.json) | 2,878 | 皮肤数组版 |
| [`voiceline.json`](voiceline.json) | 2,878 | 皮肤 ID → 台词事件（文本 + 语音直链） |
| [`voicelink.json`](voicelink.json) | 2,878 | 皮肤 ID → 台词事件语音直链 |

## 用法

```python
import requests
base = "https://huggingface.co/datasets/w3cww/AzurLaneData/resolve/main/entity/"
ships = requests.get(base + "ship_names.json").json()
print(ships["20101"])   # 女将 / Amazon / アマゾン / 아마존 / 女將
equip = requests.get(base + "equipment.json").json()["500"]
print(equip["names"], equip["icon"])
```

名字来自五服官方配置表；资源链接指向 `shared/`、`ui/<CLIENT>/`、`world/<CLIENT>/`。
