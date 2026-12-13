#!/usr/bin/env python3
"""根据 SKILL.md 生成网站目录；新 Skill 无需登记即可出现。"""
import json
import argparse
from pathlib import Path
import re
import yaml

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "docs" / "catalog.json"
DETAILS = {
    "yang-ai-daily-digest": ("研究与信息", "生成最近 48 小时的 AI 日报。", "联网 / 模型"),
    "yang-ai-people-tracker": ("个人工作流", "给 AI 人物追踪表添加一位人物。", "需现有项目"),
    "yang-anti-boring": ("写作与内容", "找出这段文字容易让人划走的位置。", "写作"),
    "yang-cover": ("视觉与设计", "根据这篇文章制作公众号封面。", "图像工具"),
    "yang-douban-movie-collector": ("数据与效率", "把这部电影添加到我的收藏表。", "本地表格 / 联网"),
    "yang-fable": ("写作与内容", "用一则寓言解释这个抽象概念。", "写作"),
    "yang-maintain-bookmark-tables": ("数据与效率", "检查并整理我的书签汇总表。", "本地表格"),
    "yang-product-research": ("研究与信息", "研究这个产品，并给出有来源的报告。", "搜索"),
    "yang-szxs-gzh": ("个人工作流", "生成四知先生的每日内容初稿。", "个人流程 / 联网"),
    "yang-x-spsz": ("写作与内容", "把这段素材整理成 X 推文和配图方案。", "写作 / 视觉"),
    "yang-zhen-fmt": ("视觉与设计", "基于参考人物生成一张新场景插画。", "参考图 / 模型"),
}


def build():
    catalog = []
    for skill in sorted((ROOT / "skills").iterdir()):
        path = skill / "SKILL.md"
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8-sig")
        frontmatter = re.match(r"\A---\s*\n(.*?)\n---", text, re.S)
        if not frontmatter:
            raise ValueError(f"frontmatter 无效: {path}")
        meta = yaml.safe_load(frontmatter.group(1))
        category, example, requirement = DETAILS.get(skill.name, ("其他", "查看 Skill 了解使用方式。", "见说明"))
        catalog.append({"name": meta["name"], "description": meta["description"], "category": category,
                        "example": example, "requirement": requirement})
    return catalog


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="检查目录是否与 Skill 信息一致")
    args = parser.parse_args()
    catalog = build()
    content = json.dumps(catalog, ensure_ascii=False, indent=2) + "\n"
    if args.check:
        if not OUTPUT.exists() or OUTPUT.read_text(encoding="utf-8") != content:
            raise SystemExit("网站目录已过期，请运行 python scripts/generate_catalog.py")
        print(f"网站目录已更新：{len(catalog)} 个 Skill")
        return
    OUTPUT.write_text(content, encoding="utf-8", newline="\n")
    print(f"已生成 {len(catalog)} 个 Skill 的目录：{OUTPUT}")


if __name__ == "__main__":
    main()
