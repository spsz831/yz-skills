# Yang Skills

个人 AI Skill 仓库：整理内容创作、研究、资料管理和个人工作流。每个 Skill 独立存放在 `skills/`，可按需安装到兼容的 Agent。

## Skill 目录

| Skill | 适用场景 | 使用范围 |
| --- | --- | --- |
| [yang-ai-daily-digest](skills/yang-ai-daily-digest/) | 采集和整理 AI 新闻日报 | 需要网络和模型服务 |
| [yang-ai-people-tracker](skills/yang-ai-people-tracker/) | 维护 AI 人物追踪表 | 依赖个人工作目录和模板 |
| [yang-anti-boring](skills/yang-anti-boring/) | 找出文字中枯燥的位置并改写 | 通用写作 |
| [yang-cover](skills/yang-cover/) | 为文章制作统一人物风格的封面 | 需要支持参考图的图像工具 |
| [yang-douban-movie-collector](skills/yang-douban-movie-collector/) | 维护电影与剧集收藏表 | 涉及个人表格、网络与 Git |
| [yang-fable](skills/yang-fable/) | 用寓言解释抽象概念 | 通用写作 |
| [yang-maintain-bookmark-tables](skills/yang-maintain-bookmark-tables/) | 整理和验证书签表 | 需要 Python 和 Excel 表格依赖 |
| [yang-product-research](skills/yang-product-research/) | 产品调研和结构化报告 | 依赖可用的搜索与文件工具 |
| [yang-szxs-gzh](skills/yang-szxs-gzh/) | 四知先生公众号与播客工作流 | 面向特定账号，依赖外部信息源 |
| [yang-x-spsz](skills/yang-x-spsz/) | X 内容、插画卡片与按需双平台运营 | 面向个人账号工作习惯 |
| [yang-zhen-fmt](skills/yang-zhen-fmt/) | 固定角色插画生成 | 有个人路径与模型配置依赖 |

Skill 的名称和用途说明见各目录的 `SKILL.md`。部分 Skill 面向个人环境；使用前先检查路径、依赖和数据位置。

## 安装与同步

需要 Python 3.9 或更新版本。克隆仓库并进入目录：

```powershell
git clone https://github.com/spsz831/yz-skills.git
cd yz-skills
python scripts/sync_skills.py list
python scripts/sync_skills.py sync --skill yang-fable
python scripts/sync_skills.py sync --skill yang-fable --apply
```

`sync` 默认只预览；添加 `--apply` 后才会写入。默认同时处理 `~/.agents/skills` 与 `~/.claude/skills`，可使用 `--target agents` 或 `--target claude` 指定一个。省略 `--skill` 会处理全部 Skill。

首次同步时，内容相同的已有文件会建立基线；内容不同的已有文件会报冲突并停止，需先人工比较。之后只会更新与上次同步基线一致的文件，不会删除安装目录里的额外文件。详情见 [安装与更新](docs/installation.md)。

原先位于仓库根目录的 Skill 已迁到 `skills/`，旧的 GitHub 目录链接需要改成 `tree/main/skills/<skill-name>`。本机已安装的 Skill 目录名不变。

## 使用示例

安装后，可以直接在支持 Skill 的 Agent 中提出任务，例如：

```text
使用 yang-fable，用寓言解释什么是机会成本。
使用 yang-product-research，研究这个产品并提供可核验的来源。
使用 yang-anti-boring，找出这段文字第一次让人失去兴趣的位置。
```

每个 Skill 的适用场景、输入、输出和限制见对应的 `SKILL.md`；实际触发方式依客户端而异。

## 校验

```powershell
python -m pip install -r requirements.txt
python scripts/validate_skills.py
python scripts/generate_catalog.py --check
python -m unittest discover -s tests
```

校验覆盖名称、元数据和 Skill 说明中的相对链接；不能替代真实任务中的功能和输出质量验证。更多使用边界见 [能力与依赖](docs/capabilities.md)。

## 增加 Skill

在 `skills/yang-<名称>/` 下添加 `SKILL.md` 和所需的资源，`name` 与目录同名；验证通过后，使用同步工具安装。新目录会被自动发现，无须修改技能清单或同步脚本。加入公开仓库前，检查示例、路径和资源中是否包含不应公开的个人数据。

展示页位于 `docs/`。新增或修改 Skill 后运行 `python scripts/generate_catalog.py` 更新网站目录；需要完善新 Skill 的分类和示例时，编辑 `scripts/generate_catalog.py`。可用 `python -m http.server 8000 --directory docs` 在本机预览，然后访问 `http://127.0.0.1:8000/`。

## 许可

除个别目录另有说明外，仓库采用 [MIT License](LICENSE)。
