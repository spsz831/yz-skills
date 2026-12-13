# 安装、检查与更新

在仓库根目录执行以下命令。Python 版本要求为 3.9 或更新版本；同步工具只依赖 Python 标准库。

```powershell
python scripts/sync_skills.py list
python scripts/sync_skills.py status
python scripts/sync_skills.py sync --skill yang-fable
python scripts/sync_skills.py sync --skill yang-fable --apply
```

`list` 自动发现 `skills/` 中包含 `SKILL.md` 的目录。`status` 检查文件；`sync` 默认预览。添加 `--apply` 后执行同步并记录基线。省略 `--skill` 时处理全部 Skill；`--target agents` 或 `--target claude` 可指定目标，默认两个都处理。

更新时先确保仓库工作副本干净，再拉取更新，然后检查和同步：

```powershell
git status --short --branch
git pull --ff-only
python scripts/sync_skills.py sync
python scripts/sync_skills.py sync --apply
```

## 本机更改与冲突

- 安装目录没有对应文件时，工具会新增；文件与仓库相同时会建立基线。
- 文件与仓库不同，且与上次同步基线一致时，工具可以更新该文件。
- 没有基线的不同文件，或自上次同步后被本机修改的文件，均视为冲突。工具在开始写入前停止整个批次；请先比较并把要保留的改动合并到仓库。
- 使用 `python scripts/sync_skills.py status --diff --skill yang-fable` 查看该 Skill 的文本冲突。输出可能包含文件原文；分享日志前应检查。二进制和大文件只显示大小，需要用本地工具比较。
- 安装目录里的额外文件会列出并保留，包括个人表格和经验文件。仓库中删除的文件不会自动从本机删除。
- 同一 Skill 在不同客户端目录下的个人数据互相独立；同步只更新 Skill 文件，不会合并或同步这些数据。选择两个客户端时，状态检查会比较同名额外文件的哈希并提示是否相同。特别是电影收藏表可能随各客户端写入而产生不同版本，请保留并使用用户确认的正式表。
- 同步工具会拒绝安装目标中的符号链接和 Windows 重解析点（如目录联接点），以免沿这些路径写入其他目录。
- 同步基线保存于用户目录下的 `.local/share/yz-skills/`，仅包含文件哈希，不包含文件内容。删除基线后，已有的不同文件会重新视作冲突。
- 工具不自动推送 GitHub；仓库修改应先验证，再自行提交和推送。同步不是后台服务。

若同步过程中出现文件系统错误，部分文件可能已经更新；处理错误后重新运行检查。同步工具不删除文件，也不会覆盖未建立基线的不同文件。

## 新增 Skill

创建 `skills/yang-<名称>/SKILL.md`，确保 frontmatter 的 `name` 与目录名一致，`description` 描述用途与触发场景。将必要的脚本或参考文件放在同一目录。运行 `python scripts/validate_skills.py` 和适当的功能测试，再预览并执行同步。

目录迁移后 GitHub 新链接为 `https://github.com/spsz831/yz-skills/tree/main/skills/<skill-name>`；仓库根目录的旧链接不再有效。
