# yang-douban-movie-collector

个人影视收藏管理 Skill，配套 Excel 收藏表，支持电影、电视剧、迷你剧、综艺和纪录片。

当前版本：`v1.2.4`（本仓库继续维护）

## 能做什么

- 追加或更新影视收藏
- 核对年份、类型、导演、豆瓣评分和豆瓣 ID
- 自动区分电影与电视剧工作表
- 支持集数、季数、观看状态和备注
- 支持两个网盘链接，并为网盘和豆瓣链接生成可点击超链接
- 检查重复片名、缺少评分、缺少集数和异常链接
- 全部条目因重复等原因被跳过时，不重新保存或修改原表；重复豆瓣 ID 不会自动选择一行
- 将收藏表同步到个人 GitHub 私有仓库

电影和电视剧分别写入对应工作表。旧收藏表如果缺少 `电视剧收藏`，录入电视剧时会停止并提示；脚本不会擅自创建工作表或把电视剧写入电影表。

## 换电脑首次使用

先登录 GitHub，并确保账号有私有仓库 `spsz831/movie-collection` 的访问权限。

```powershell
git clone https://github.com/spsz831/yz-skills.git
python yz-skills/skills/yang-douban-movie-collector/scripts/setup_movie_collection.py
```

初始化脚本会自动：

1. 定位当前电脑的 Codex skills 目录。
2. 如果尚未安装，安装 `yang-douban-movie-collector`；已有安装会保留，不覆盖本机修改。
3. 克隆个人影视收藏私有仓库。
4. 仅在目标表不存在时复制 Excel；若已有表与仓库版本不同，停止并保留本机表。

已有 Skill 可使用 [yz-skills 同步工具](https://github.com/spsz831/yz-skills/blob/main/docs/installation.md)预览差异并安全更新。初始化不会自动合并收藏表。

如果需要自定义路径：

```powershell
python setup_movie_collection.py `
  --skills-dir "你的 Codex skills 目录" `
  --collection-dir "你的 movie-collection 仓库目录"
```

## 日常使用

收藏电影或电视剧时，直接对 Codex 说：

```text
收藏电影《电影名称》
链接：https://pan.quark.cn/s/xxxxx
```

继续收藏时始终使用同一份正式 Excel 表格，不新建副本。可在 `~/.config/yang-skills/yang-douban-movie-collector.json` 以 `xlsx` 字段配置正式表的绝对路径；同一用户的通用 Agent 和 Claude Code 会读取这份共享配置。未配置时，多个客户端的表不一致会停止并要求指定；已配置的表不存在时不会切换到备份。

使用 `python sync_movie_collection.py --show-path` 只查看当前正式表路径，不会访问 Git 或修改表格。`--xlsx` 可对单次操作指定其他表。

## 数据检查

```powershell
python audit_movie_collection.py `
  --xlsx "正式收藏表路径" `
  --check-links
```

可检查实际存在和缺失的工作表、重复片名、缺少评分、缺少链接、缺少集数/季数、链接格式和访问失败。只加 `--check-links` 时才会联网检查链接可访问性。

## 同步 GitHub

```powershell
python sync_movie_collection.py
```

脚本会使用共享配置或指定的正式收藏表定位私有仓库，并检查仓库是否干净、是否在 main 分支，以及 origin 的拉取和推送目标是否符合预期。没有共享配置且客户端的表不一致，或远端表刚更新且与本机表不一致时会停止；先比较后明确指定正式表。仓库与本机的表不同且不存在匹配的同步基线时也会停止，只有检查过两份表、确认用本机表替换仓库表后才加 `--allow-replace`。同步基线保存在私人仓库的 Git 元数据中，不进入提交。也可以手动指定路径：

```powershell
python sync_movie_collection.py `
  --xlsx "正式收藏表路径" `
  --repo "movie-collection 仓库路径"
```

## 观看状态

支持四种状态：

- `想看`
- `已看`
- `弃看`
- `重看`

表格中可通过下拉选项修改，状态单元格会使用不同颜色标记。
