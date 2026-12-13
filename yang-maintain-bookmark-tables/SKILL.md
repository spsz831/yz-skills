---
name: yang-maintain-bookmark-tables
description: Maintain "XX书签汇总.xlsx" bookmark summary tables (9-column format：序号/名称/URL/类别/网站类型/功能定位/是否重复/备注/添加日期). Use when adding new bookmarks (entry.py add, capture.py one-shot capture), enriching the four content columns (ai_enrich.py LLM-assisted), sorting by category with CAT_ORDER, verifying tables pass the seven validation metrics (空值/笼统类型/旧式引用/断档/悬空/跨sheet/残行 must all be 0), cleaning duplicate rows and residual rows, moving bookmarks between tables or sheets (move_entry.py), checking cross-table consistency, or styling tables uniformly. Also supports URL auto-inference (infer_from_url.py), browser bookmark import/export (import_html.py / export_bookmarks.py / reconcile.py two-way sync), library-wide stats (report_summary.py), URL health checks (check_urls.py, health_check_auto.py scheduled), a searchable portal page (build_portal.py), and AI audit reports (ai_audit.py).
---

# Maintain Bookmark Tables

维护 `XX书签汇总.xlsx` 系列表格（openpyxl 操作，Windows 下先 `sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')`）。

**自定义入口**：所有硬编码默认值集中在 `scripts/config.py`（表结构/样式/词表/引用语法/内置规则）。开箱即用作者的书签表结构；别人适配自己的表，改 config.py 即可，无需动脚本。详见 README.md。

**多 sheet 文件**：`AI书签汇总.xlsx` 是唯一多 sheet 文件（12 个 AI 子表合一，每 sheet 一个子类，9 列结构独立）。`verify_table` / `sort_table` / `style_table` / `infer_from_url` 均已支持多 sheet；`sort_table --sheet` 可指定排序的 sheet。

完整规范见 [references/rules.md](references/rules.md)，以下为工作流速查。

## 工作流

### 0. 日常增删改（统一入口 entry.py）

新增 / 修改 / 删除一条书签，一个命令搞定——自动查重、自动重编号、写前自动备份：

```bash
# 新增：全库查重 → 同类末尾插入 → 填当天日期
python scripts/entry.py add "名称" "https://url" --table XX书签汇总.xlsx \
    [--cat 类别] [--desc 功能定位] [--type 网站类型] [--sheet 名] [--infer]

# 修改：按 URL 定位，只改指定列
python scripts/entry.py update --table XX书签汇总.xlsx --url <url> --set 类别=新类别,备注=xxx

# 删除：先预览，确认后执行（--dry-run 只看，--yes 跳过确认）
python scripts/entry.py delete --table XX书签汇总.xlsx --url <url> --dry-run
python scripts/entry.py delete --table XX书签汇总.xlsx --url <url> --yes
```

- **add 自动全库查重**：同 URL 已在其他表/本表收录 → 拒绝插入（`--force` 强制；`--infer` 自动推断类别/类型）
- **update 只改指定列**：`--set 列=值,列=值`，未知列名直接报错
- **delete 先预览**：列出整行内容再确认；`--dry-run` 只预览不删
- **写前自动备份**：改动前存 `<表>.bak.xlsx`，删错可回滚（`--no-backup` 关闭）
- **写后提示**：自动重编号后，跑 `style_table.py` 恢复样式 + `verify_table.py` 验证
- 同文件多 sheet 用 `--sheet` 指定目标 sheet

### 1. 新增 / 编辑书签

在对应类别的表格末尾追加一行并补齐 9 列：

- **类别**：用该表已有的统一分类词汇，不造新词
- **网站类型**：`平台·业务` 格式（如 `官网·AI导航`、`GitHub·开源模型`），**禁止**笼统值
- **功能定位**：30~60 字一句话说明用途
- **是否重复**：其他表已收录则标 `是`，备注写 `重复：同源已收录于XX书签汇总.xlsx`
- **备注**：作者/平台 + 同源引用
- **添加日期**：当天 `YYYY-MM-DD`

若同源引用：`与同表『与该行名称列完全一致的名称』同源`。

### 2. 优化现有表（补四列 + 排序）

对每行逐条判断并补全四列：

1. 写出 `ENRICH = {序号: [类别, 网站类型, 功能定位, 备注]}`，逐行填充
2. 重点修复残留旧式引用：
   - `与序号N 同源` → 按同域名/同名语义重配为 `与同表『名称』同源`（**序号已因历史排序失效，不能机械替换，必须核对目标行**）
   - `与同表「」` / 与「X」同源 → 转成 `『』`
3. 用 `scripts/sort_table.py` 排序：
   - 先读全表，按业务语义生成 `CAT_ORDER`（类别顺序列表），把同一主题的类别排在一起
   - 运行 `python scripts/sort_table.py <xlsx> --order "类别A,类别B,..."`
4. 验证（第 4 步）

### 3. 验证

```bash
python scripts/verify_table.py <xlsx> [...]
```

七指标**必须全 0**：空值 / 笼统类型 / 旧式引用 / 类别断档 / 悬空 / **跨sheet** / **残行**。任一非 0 即返回 exit 1，修复后重跑。脚本会列出具体行。索引表（书签整理最终清单，4列结构）脚本自动跳过。

- **同名行悬空** → 给名称列补区分后缀（URL/功能），让引用精确命中
- **别名引用悬空** → 把备注引用统一成名称列实际值（或名称列补成引用值）
- **跨sheet**（`同表『X』` 的 X 在文件其他 sheet）→ 去掉「同表」，改成 `与『X』同源（见AI书签汇总.xlsx某sheet）`
- **残行**（名称列为空但其余列有内容）→ 确认该 URL 是否已完整收录，是则删（复制残留），否则补齐 9 列
- 改/截断长名时先 grep 所有引用它的行，避免反向悬空

### 4. 去重清理

```bash
python scripts/dedup_report.py <xlsx>        # 列出重复项（默认只报告）
python scripts/dedup_report.py <xlsx> --delete  # 确认后删除重复行并重编号
```

删除前会打印清单并要求输入 `y`。默认不删，仅标记。

### 5. 跨表一致性检查

```bash
python scripts/cross_table_check.py [目录]
```

检查：悬空引用（`与同表『X』` 目标名不存在）、跨表引用文件缺失、同 URL 跨表重复（**已标「是否重复=是」归为已处理，只报未标记的**）。发现后逐处修复。

### 6. 表格美化（统一样式）

所有书签汇总表统一美化，用脚本而非手改：

```bash
python scripts/style_table.py <xlsx> [...]      # 9列书签表
python scripts/style_index.py <xlsx> [...]      # 索引表（书签整理最终清单）
```

样式规范（全表一致，与 9 列书签表同体系）：

- **表头**：微软雅黑 11 加粗、白字、深蓝底 `3867A6`、居中、行高 26
- **数据行**：微软雅黑 10.5、细边框（深灰 `999999`，WPS 清晰可见）、从第一数据行起浅蓝 `EEF4FB`/白 **隔行交替**（斑马纹）
- **对齐**：序号/类别/网站类型/是否重复/添加日期 居中；名称/URL/功能定位/备注 左对齐+换行；URL 蓝字 `2563EB`
- **列宽**：序号5 / 名称38 / URL50 / 类别14 / 网站类型14 / 功能定位32 / 是否重复10 / 备注30 / 添加日期12
- **筛选+冻结**：顶部第一行自动筛选 + 冻结首行（`freeze_panes='A2'`）
- **幂等**：全格式统一（字体/行高/对齐/边框/填充/URL蓝字/筛选/冻结），可反复跑

**写回行序后必须重跑 style_table**：排序（sort_table）/移表（move_entry）/删行（dedup --delete）都只搬内容不搬样式，斑马纹会错位——三个操作完成后统一跑 `style_table.py` 恢复。

**美化边界**：行高 22 是统一基线不逐行拉高；列宽固定不手动改（全库一致利于跨表对比）；筛选/冻结/边框由脚本统一加且幂等，手动拖筛选/拖冻结线/调边框色都会在重跑时被重置——排版问题一律改脚本重跑，不手改单格。

**索引表（书签整理最终清单）**：用 `style_index.py`，列1表/列3所属类别/列4说明 左对齐+换行，列2条数居中，**合计行浅黄底加粗**（FFF2CC）突出。

### 7. 书签移表

把一条书签从 A 表移到 B 表（含同文件跨 sheet），按 URL 定位、按名称锚点插入、双表自动重编号：

```bash
python scripts/move_entry.py --from src.xlsx --url <url> --to dst.xlsx \
    [--from-sheet 源sheet] [--to-sheet 目标sheet] [--cat 新类别] \
    [--before "名称"] [--after "名称"] [--dry-run]
```

同文件跨 sheet 移动（如 AI 文件内移子表）传同一 `--from`/`--to` + 两个 sheet 名。默认插到目标表同类别末尾；`--dry-run` 先看位置。写回后跑 `style_table.py` 恢复美化，再 `verify_table.py` 确认无悬空/跨sheet。

### 8. 自动辅助（推断 / 导入 / 统计 / 健康检查）

四个只读脚本把机械判断降为"脚本建议 + 人工确认"，完整规范见 [references/rules.md](references/rules.md) §10：

```bash
python scripts/infer_from_url.py <url> [...];        # URL → 网站类型/类别 建议（内置规则+库学习）
python scripts/infer_from_url.py <url> --table       # 额外建议"进哪张表"（域名→表 库学习）
python scripts/infer_from_url.py <url> --online      # 兜底时联网抓 title 作证据
python scripts/infer_from_url.py <xlsx> --enrich     # 给表批量出建议清单
python scripts/import_html.py <bookmarks.html|urls.txt> --infer  # 书签 HTML 或纯 URL 清单 → 待入库清单
python scripts/report_summary.py --dir . --out report.md  # 全库统计报告
python scripts/check_urls.py <xlsx> [--skip 域名]     # URL 健康检查（需联网）
python scripts/dedup_report.py <xlsx> --suggest      # 归一化后重复候选组
python scripts/export_bookmarks.py --dir . --out bookmarks.html  # 表格 → 浏览器书签 HTML（多机同步）
```

要点：

- **推断是建议起点**：域名级粗粒度，行级细粒度仍需人工/LLM 确认；`--table` 只在库中见过该域名时才建议进哪张表
- **导入不写表**：输出清单（含建议表），确认后走新增流程；纯 URL 文本每行一个 URL，或 `名称 || URL`
- **健康检查会真实发请求**：全库需 `--limit`，防爬站点 `--skip`；`--online` 同样发请求，仅对兜底 URL
- 新增书签半自动流程：URL → `infer --table` 分表 → 用该表词汇补类别/类型/定位 → 追加到表尾 → `verify_table` 验证

### 9. 自动化闭环（捕获 / 补全 / 健康 / 门户 / 同步 / 审计）

把书签价值链两端补齐：**发现端零摩擦入库**、**消费端可搜索**、**生命周期自动治理**。完整规范见 [references/rules.md](references/rules.md) §12。

```bash
# 零摩擦捕获：URL → 建议清单 → 一键入库（复用 entry.add_cmd，自动查重/备份/重编号）
python scripts/capture.py https://example.com                 # 只出清单
python scripts/capture.py https://example.com --add --yes     # 一键写表

# AI 自动补全：LLM 直连补四列（key 从环境变量 AI_API_KEY 读，不进 config.py）
python scripts/ai_enrich.py AI书签汇总.xlsx                   # 预览
python scripts/ai_enrich.py AI书签汇总.xlsx --apply           # 写回（自动备份）

# 自动健康检查：最小侵入写回备注（仅死链/错误追加 ` | 检查:日期 状态:X`），幂等
python scripts/health_check_auto.py --dir . --limit 200 --write --log health.log

# 检索门户：全库 → 单文件可搜索 HTML（零依赖，双击即用）
python scripts/build_portal.py --dir . --out portal.html

# 双向同步：浏览器书签 ↔ 表（--sync 补 only_in_html，--export 表→浏览器）
python scripts/reconcile.py bookmarks.html --dir .             # 只出 diff
python scripts/reconcile.py bookmarks.html --dir . --sync      # 浏览器→表

# 智能审计：分层采样控制 LLM 调用量（全库 1800+ 条 → 1-3 次调用）
python scripts/ai_audit.py --dir . --out audit.md
```

关键约定：

- **LLM key 只从环境变量 `AI_API_KEY` 读**（ai_enrich/ai_audit），绝不落进 config.py / 公开仓库
- **自动化写回都可逆**：capture/ai_enrich --apply/health_check --write/reconcile --sync 写前自动备份 `<表>.bak.xlsx`
- **health_check 最小侵入**：只改死链/错误的备注（追加检查尾巴），健康行不动，类别/类型不改；状态转好自动剥尾巴还原
- **reconcile 补入决策链**：文件夹路径 → 表名模糊匹配 → 兜底默认表；只补 only_in_html，不改已有行
- 定时自动化（Windows 任务计划程序）示例见 rules.md §12.3（每日 9 点健康检查）

## 关键规则（速查）

- **引用禁用序号**，只用名称：`与同表『完整名称』同源`；名称须与目标行精确一致
- **网站类型**必须是 `平台·业务`，禁 `在线工具/官网/GitHub/B站/国内平台/国外平台` 等笼统值
- **类别词汇统一**，不造同义新词
- **不删除重复项**，仅标 `是` + 备注去向；`是` 含两种语义——`重复：`/同 URL 是真重复（可删），`与同表『X』同源` 是子页（保留）；清理须人工确认
- 排序与重编号后**序号不可再作为引用依据**

## Resources

- `scripts/entry.py` — 日常增删改统一入口（add/update/delete，自动查重+重编号+备份）
- `scripts/verify_table.py` — 七指标验证（空值/笼统/旧引用/断档/悬空/跨sheet/残行，列出具体行）
- `scripts/sort_table.py` — 类别优先排序 + 重编号
- `scripts/dedup_report.py` — 重复项报告（--suggest 归一化候选）/ 确认删除
- `scripts/cross_table_check.py` — 跨表一致性检查（同 URL 已标重复不告警）
- `scripts/move_entry.py` — 书签移表（URL 定位 + 名称锚点 + 双表重编号，支持同文件跨 sheet）
- `scripts/infer_from_url.py` — URL → 网站类型/类别 推断（内置规则+库学习）+ `--table` 分表建议 + `--online` 联网证据
- `scripts/import_html.py` — 书签 HTML 或纯 URL .txt 导入为待入库清单（可带推断 + 建议表）
- `scripts/report_summary.py` — 全库统计报告（规模/概况/重复/失效/低频词汇）
- `scripts/check_urls.py` — URL 健康检查（需联网，HEAD 优先）
- `scripts/style_table.py` — 9列书签表统一美化（表头深蓝白字 + 数据行斑马纹）
- `scripts/style_index.py` — 索引表统一美化（斑马纹 + 合计行浅黄突出）
- `scripts/export_bookmarks.py` — 表格 → 浏览器书签 HTML 导出（单sheet表=顶层文件夹，多sheet表=组+子文件夹）
- `scripts/capture.py` — 零摩擦捕获（URL → 建议清单 → 一键入库，复用 entry.add_cmd）
- `scripts/ai_enrich.py` — AI 自动补全（LLM 直连补四列，key 走 AI_API_KEY 环境变量）
- `scripts/health_check_auto.py` — 自动健康检查（最小侵入写回备注 + 日志，幂等）
- `scripts/build_portal.py` — 检索门户（全库 → 单文件可搜索 HTML）
- `scripts/reconcile.py` — 双向同步（浏览器书签 ↔ 表，--sync 补入 / --export 导出）
- `scripts/ai_audit.py` — 智能审计（分层采样 + LLM 健康报告）
- `references/rules.md` — 完整规范（表格结构 / 类型细分 / 名称引用 / 验证指标 / 排序 / 去重 / 跨表 / 自动辅助脚本 / 自动化闭环）
