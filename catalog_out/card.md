---
license: unknown
pretty_name: Azur Lane Art Assets
---

# 碧蓝航线美术资源库

**523,533** 张图片 · **25,871** 个骨架/配置/音频文件 · **77.5 GB** · 五服 UI + 跨服通用美术资源，随游戏版本自动更新。

> 📖 **完整分类目录：[`index/README.md`](index/README.md)** · 机器可读总表：[`index/catalog.json`](index/catalog.json)

## 按类型找

| 类型 | 内容 | 入口 |
|---|---|---|
| **立绘** | 舰娘与角色全身立绘，含按 mesh UV 还原的碎片 | [`index/by-category/painting.json`](index/by-category/painting.json) |
| **Q 版小人** | 战斗/界面中的 SD 角色，Spine 骨架 + 图集 + 站立姿势渲染 | [`index/by-category/chibi.json`](index/by-category/chibi.json) |
| **动态立绘** | Spine / Live2D 动态角色演出 | [`index/by-category/dynamic.json`](index/by-category/dynamic.json) |
| **头像与肖像** | 舰娘头像、方形头像、横条头像、指挥喵头像 | [`index/by-category/portrait.json`](index/by-category/portrait.json) |
| **图标** | 装备、道具、技能、勋章、稀有度等功能性图标 | [`index/by-category/icon.json`](index/by-category/icon.json) |
| **界面图集** | 界面页面、按钮、边框、活动页，按 SpriteAtlas 切片 | [`index/by-category/ui.json`](index/by-category/ui.json) |
| **背景** | 加载、商店、活动、帮助等场景背景与横幅 | [`index/by-category/background.json`](index/by-category/background.json) |
| **场景与地图** | 关卡地图、大世界、战场元素、敌方单位 | [`index/by-category/scene.json`](index/by-category/scene.json) |
| **家具与宿舍** | 后宅 / 宿舍 3D、家具、宿舍主题与收藏 | [`index/by-category/furniture.json`](index/by-category/furniture.json) |
| **岛屿** | 岛屿玩法的场景、道具与照片 | [`index/by-category/island.json`](index/by-category/island.json) |
| **其他** | 预制体、字体、配置等无法归入上述类型的内容 | [`index/by-category/other.json`](index/by-category/other.json) |

## 目录约定

```text
shared/           语言无关，取自国服：立绘 / Q版小人 / 动态立绘 / 宿舍 / 岛屿 / 音频
ui/<CLIENT>/      五服各自的本地化界面，按页切片
world/<CLIENT>/   五服各自的图标、地图、家具、章节插画
index/            分类目录与分片索引（本页的索引入口）
state/            增量同步用的 hash 版本记录
```

`CLIENT` 为 `EN` / `CN` / `JP` / `KR` / `TW`。

## 处理方式

- SpriteAtlas 按 `textureRect` 切片，一图一文件；
- 立绘碎片用 `-mesh.obj` 的 UV 重新拼回整图；
- Q 版小人保留 Spine 骨架与图集，并附站立姿势 PNG；
- `cue/*.b` 是 CRI ACB 容器，用 vgmstream 解码后转 Ogg Vorbis。

## 说明

资源版权归 Manjuu / Yongshi / Yostar 所有，仅供个人非商业存档与研究使用。
