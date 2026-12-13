#!/usr/bin/env python3
"""列出、比较和同步个人 Skill；默认只预览，不删除安装目录里的文件。"""
import argparse
import difflib
import hashlib
import json
import os
from pathlib import Path
import stat
import tempfile

REPO = Path(__file__).resolve().parent.parent
SOURCE = REPO / "skills"
TEXT = {".md", ".yaml", ".yml", ".json", ".py", ".ps1", ".cmd", ".ts", ".txt", ".html", ".example", ".gitignore"}


def is_link_or_reparse(path):
    """拒绝符号链接和 Windows 重解析点，包括目录联接点。"""
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    return stat.S_ISLNK(info.st_mode) or bool(getattr(info, "st_file_attributes", 0) & 0x400)


def reject_linked_path(root, path):
    """检查安装根和其下路径，避免遍历现有链接。"""
    if is_link_or_reparse(root):
        raise ValueError(f"不支持链接或重解析点：{root}")
    for part in path.relative_to(root).parts:
        root = root / part
        if is_link_or_reparse(root):
            raise ValueError(f"不支持链接或重解析点：{root}")


def digest(path):
    data = path.read_bytes()
    if path.suffix.lower() in TEXT or path.name in {".gitignore", "LICENSE"}:
        data = data.replace(b"\r\n", b"\n")
    return hashlib.sha256(data).hexdigest()


def skill_files(folder):
    result = {}
    for p in sorted(folder.rglob("*")):
        rel = p.relative_to(folder)
        if (any(x in {".git", "__pycache__"} for x in rel.parts)
                or p.name.endswith(".pyc") or p.name == ".env"
                or (p.name.startswith(".env.") and p.name != ".env.example")):
            continue
        if is_link_or_reparse(p):
            raise ValueError(f"不支持链接或重解析点：{p}")
        if p.is_file():
            result[rel.as_posix()] = digest(p)
    return result


def atomic_write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        try:
            f.write(data)
        except BaseException:
            tmp.unlink(missing_ok=True)
            raise
    try:
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def load_state(path):
    if not path.exists():
        return {}
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"同步记录格式无效：{path}")
    return value


def show_diff(src_path, dest_path, client, name, rel):
    def summary():
        print(f"  二进制文件或文件过大：本机 {dest_path.stat().st_size} 字节，仓库 {src_path.stat().st_size} 字节；请使用本地工具比较。")
    if (src_path.suffix.lower() not in TEXT and src_path.name not in {".gitignore", "LICENSE"}) or max(src_path.stat().st_size, dest_path.stat().st_size) > 1_000_000:
        return summary()
    try:
        before = dest_path.read_bytes().decode("utf-8-sig").splitlines()
        after = src_path.read_bytes().decode("utf-8-sig").splitlines()
    except UnicodeDecodeError:
        return summary()
    lines = difflib.unified_diff(before, after, fromfile=f"本机/{client}/{name}/{rel}", tofile=f"仓库/{name}/{rel}", lineterm="")
    for index, line in enumerate(lines):
        if index == 200:
            print("...差异超过 200 行，已截断；请使用本地比较工具查看完整内容。")
            break
        print(line)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("action", choices=["list", "status", "sync"])
    ap.add_argument("--skill", help="指定一个 Skill，省略时处理全部")
    ap.add_argument("--target", choices=["agents", "claude", "both"], default="both")
    ap.add_argument("--apply", action="store_true", help="实际写入；sync 默认只预览")
    ap.add_argument("--diff", action="store_true", help="显示冲突文本的差异（可能包含文件内容）")
    ap.add_argument("--agents-dir", type=Path, default=Path.home() / ".agents" / "skills")
    ap.add_argument("--claude-dir", type=Path, default=Path.home() / ".claude" / "skills")
    ap.add_argument("--state-dir", type=Path, default=Path.home() / ".local" / "share" / "yz-skills")
    args = ap.parse_args()
    if is_link_or_reparse(SOURCE):
        raise ValueError(f"Skill 源目录不能是链接或重解析点：{SOURCE}")
    skills = {}
    for p in SOURCE.iterdir():
        if is_link_or_reparse(p):
            raise ValueError(f"Skill 源目录不能包含链接或重解析点：{p}")
        if p.is_dir() and (p / "SKILL.md").is_file():
            skills[p.name] = p
    if args.skill and args.skill not in skills:
        ap.error(f"找不到 Skill：{args.skill}")
    names = sorted([args.skill] if args.skill else skills)
    if args.action == "list":
        print("\n".join(names))
        return 0
    if args.apply and args.action != "sync":
        ap.error("--apply 只能与 sync 一起使用")
    targets = {"agents": args.agents_dir, "claude": args.claude_dir}
    targets = {k: v for k, v in targets.items() if args.target in ("both", k)}
    if len({p.resolve() for p in targets.values()}) != len(targets):
        raise ValueError("两个客户端的安装目录不能相同")
    operations = []
    conflicts = []
    states = {}
    extras_by_path = {}
    totals = {"一致": 0, "新增": 0, "更新": 0, "冲突": 0, "本机额外": 0, "仓库已移除": 0}
    for client, target in targets.items():
        if is_link_or_reparse(target):
            raise ValueError(f"安装根目录不能是链接或重解析点：{target}")
        if target.resolve() == SOURCE.resolve() or target.resolve().is_relative_to(SOURCE.resolve()):
            raise ValueError(f"安装目录不能位于仓库 Skill 源目录：{target}")
        state_file = args.state_dir / f"{client}.json"
        state = load_state(state_file)
        states[client] = (state_file, state)
        for name in names:
            src, dest = skills[name], target / name
            reject_linked_path(target, dest)
            source_files = skill_files(src)
            local_files = skill_files(dest) if dest.exists() else {}
            baseline = state.get(name, {})
            if not isinstance(baseline, dict):
                raise ValueError(f"同步记录格式无效：{state_file} / {name}")
            for rel, expected in source_files.items():
                local = local_files.get(rel)
                prior = baseline.get(rel)
                if local == expected:
                    kind = "一致"
                elif local is None:
                    kind = "新增"
                elif prior is not None and local == prior:
                    kind = "更新"
                else:
                    kind = "冲突"
                    conflicts.append(f"{client}/{name}/{rel}")
                if kind != "一致":
                    print(f"{kind}: {client}/{name}/{rel}")
                if kind == "冲突" and args.diff:
                    show_diff(src / rel, dest / rel, client, name, rel)
                totals[kind] += 1
                operations.append((client, name, rel, kind, expected, src / rel, dest / rel))
            extra = sorted(local_files.keys() - source_files.keys())
            if extra:
                print(f"保留本机额外文件: {client}/{name} ({len(extra)} 个)")
                for rel in extra:
                    reason = "仓库已移除" if rel in baseline else "本机额外"
                    totals[reason] += 1
                    print(f"  {reason}: {rel}")
                    extras_by_path.setdefault((name, rel), {})[client] = local_files[rel]
            print(f"检查: {client}/{name} ({len(source_files)} 个仓库文件)")
    for (name, rel), copies in sorted(extras_by_path.items()):
        if len(copies) > 1:
            status = "相同" if len(set(copies.values())) == 1 else "不同"
            print(f"本机额外文件跨客户端内容{status}: {name}/{rel}；这些副本不会自动同步。")
    print("汇总: " + "，".join(f"{key} {value}" for key, value in totals.items()))
    if conflicts:
        print(f"发现 {len(conflicts)} 个冲突；本次未写入。请先比较并合并本机内容。")
        return 1
    if args.action == "sync" and args.apply:
        for client, name, rel, kind, expected, src, dest in operations:
            if kind in {"新增", "更新"}:
                # Recheck immediately before writing to avoid overwriting a concurrent local edit.
                reject_linked_path(targets[client], dest)
                prior = states[client][1].get(name, {}).get(rel)
                if dest.exists() and (prior is None or digest(dest) != prior):
                    raise ValueError(f"写入前文件发生变化：{dest}")
                atomic_write(dest, src.read_bytes())
            states[client][1].setdefault(name, {})[rel] = expected
        for path, state in states.values():
            atomic_write(path, (json.dumps(state, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8"))
        print("同步完成；未删除本机额外文件。")
    elif args.action == "sync":
        print("预览完成；加 --apply 才会写入并记录同步基线。")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"错误：{exc}")
        raise SystemExit(2)
