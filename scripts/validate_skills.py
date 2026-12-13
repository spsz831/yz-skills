#!/usr/bin/env python3
"""校验 Skill 名称、元数据及 SKILL.md 内的相对 Markdown 链接。"""
from pathlib import Path
import re
from urllib.parse import unquote

try:
    import yaml
except ImportError:
    raise SystemExit("请先安装 PyYAML：python -m pip install -r requirements.txt")

ROOT = Path(__file__).resolve().parent.parent / "skills"
ALLOWED = {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}


def main():
    errors = []
    warnings = []
    skills = sorted(p for p in ROOT.iterdir() if p.is_dir())
    if not skills:
        errors.append("skills/ 中没有 Skill 目录")
    for skill in skills:
        md = skill / "SKILL.md"
        if not md.is_file():
            errors.append(f"{skill.name}: 缺少 SKILL.md")
            continue
        if not re.fullmatch(r"yang-[a-z0-9]+(?:-[a-z0-9]+)*", skill.name) or len(skill.name) > 64:
            errors.append(f"{skill.name}: 名称必须是 yang- 开头的小写连字符名称，最长 64 个字符")
        content = md.read_text(encoding="utf-8-sig")
        match = re.match(r"\A---\s*\n(.*?)\n---\s*(?:\n|$)", content, re.S)
        if not match:
            errors.append(f"{skill.name}: 缺少 YAML frontmatter")
            continue
        try:
            meta = yaml.safe_load(match.group(1))
        except yaml.YAMLError as exc:
            errors.append(f"{skill.name}: YAML 无效：{exc}")
            continue
        if not isinstance(meta, dict):
            errors.append(f"{skill.name}: frontmatter 必须是映射")
            continue
        if meta.get("name") != skill.name:
            errors.append(f"{skill.name}: name 与目录不一致")
        desc = meta.get("description")
        if not isinstance(desc, str) or not desc.strip() or len(desc) > 1024:
            errors.append(f"{skill.name}: description 应为 1–1024 字符")
        extra = set(meta) - ALLOWED
        if extra:
            warnings.append(f"{skill.name}: 非标准 frontmatter 字段 {', '.join(sorted(extra))}")
        agent_file = skill / "agents" / "openai.yaml"
        if agent_file.exists():
            try:
                agent = yaml.safe_load(agent_file.read_text(encoding="utf-8-sig")) or {}
                prompt = agent.get("interface", {}).get("default_prompt", "")
                if "$" in prompt and f"${skill.name}" not in prompt:
                    errors.append(f"{skill.name}: openai.yaml 的默认调用名称不一致")
            except (yaml.YAMLError, AttributeError) as exc:
                errors.append(f"{skill.name}: openai.yaml 格式无效：{exc}")
        for link in re.findall(r"(?<!!)\]\(([^)]+)\)", content):
            link = link.split("#", 1)[0].strip().split(" ", 1)[0]
            if not link or re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", link) or link.startswith(("/", "<")):
                continue
            target = (skill / unquote(link)).resolve()
            if not target.is_relative_to(skill.resolve()) or not target.exists():
                errors.append(f"{skill.name}: 无效相对链接 {link}")
        for document in skill.rglob("*.md"):
            text = document.read_text(encoding="utf-8-sig")
            for ref in set(re.findall(r"`((?:references|standards|scripts|config|assets)/[\w.\-/]+\.(?:md|py|ps1|json|ts|txt))`", text)):
                if not (skill / ref).is_file():
                    errors.append(f"{skill.name}/{document.relative_to(skill)}: 引用了不存在的文件 {ref}")
    readme = ROOT.parent / "README.md"
    if readme.exists():
        listed = set(re.findall(r"\]\(skills/(yang-[a-z0-9-]+)/\)", readme.read_text(encoding="utf-8")))
        actual = {p.name for p in skills}
        for name in sorted(actual - listed):
            errors.append(f"README 缺少目录项 {name}")
        for name in sorted(listed - actual):
            errors.append(f"README 目录项不存在 {name}")
    for item in warnings:
        print("提示:", item)
    for item in errors:
        print("错误:", item)
    print(f"检查 {len(skills)} 个 Skill：{len(errors)} 个错误，{len(warnings)} 个提示")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
