# -*- coding: utf-8 -*-
"""将正式收藏表同步到个人 GitHub 私有仓库。"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import urlsplit


DEFAULT_REPO = Path(r"D:\yangzhen\workskill\movie_collection_repo")
DEFAULT_REMOTE = "https://github.com/spsz831/movie-collection.git"
TABLE_NAME = "2026-09-04_电影资源收藏表.xlsx"


def default_skill_dir():
    return Path(__file__).resolve().parent.parent


def file_hash(path):
    if not path.is_file():
        return None
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def installed_skill_dirs():
    return [default_skill_dir(), *(Path.home() / root / "skills" / "yang-douban-movie-collector"
                                   for root in (".agents", ".claude", ".codex"))]


def shared_config_path():
    override = os.environ.get("YANG_MOVIE_CONFIG")
    return Path(override).expanduser() if override else Path.home() / ".config" / "yang-skills" / "yang-douban-movie-collector.json"


def configured_xlsx():
    config = shared_config_path()
    if not config.exists():
        if os.environ.get("YANG_MOVIE_CONFIG"):
            raise ValueError("YANG_MOVIE_CONFIG 指定的配置文件不存在。")
        return None
    settings = json.loads(config.read_text(encoding="utf-8-sig"))
    if not isinstance(settings, dict) or not isinstance(settings.get("xlsx"), str) or not settings["xlsx"].strip():
        raise ValueError("收藏表配置无效：xlsx 必须是非空的绝对路径。")
    path = Path(settings["xlsx"]).expanduser()
    if not path.is_absolute():
        raise ValueError("收藏表配置无效：xlsx 必须是绝对路径。")
    if not path.is_file():
        raise ValueError(f"配置的正式收藏表不存在：{path}；已停止，不会切换到其他副本。")
    return path


def remote_identity(value):
    """比较仓库地址时不输出或保留 URL 中的凭证。"""
    value = value.strip()
    if value.startswith("git@github.com:"):
        value = "https://github.com/" + value.split(":", 1)[1]
    parts = urlsplit(value)
    if parts.hostname:
        if parts.scheme not in {"https", "ssh"}:
            raise ValueError("远端地址必须使用 HTTPS 或 SSH。")
        if parts.query or parts.fragment:
            raise ValueError("远端地址不得包含查询参数或片段。")
        default_port = 443 if parts.scheme == "https" else 22
        port = parts.port if parts.port not in (None, default_port) else None
        return (parts.hostname.lower(), port, parts.path.rstrip("/").removesuffix(".git"))
    return ("local", str(Path(value).expanduser().resolve()))


def save_baseline(path, source, digest):
    state = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    if not isinstance(state, dict):
        raise ValueError("收藏表同步记录格式无效，已停止。")
    state[str(source.resolve())] = digest
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as f:
        temp = Path(f.name)
        try:
            json.dump(state, f, ensure_ascii=False, indent=2)
        except BaseException:
            temp.unlink(missing_ok=True)
            raise
    try:
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def find_existing_repo():
    candidates = [
        Path(os.environ.get("MOVIE_COLLECTION_REPO", "")) if os.environ.get("MOVIE_COLLECTION_REPO") else None,
        Path.cwd() / "movie-collection",
        Path.cwd() / "movie_collection_repo",
        Path.home() / "movie-collection",
        Path.home() / "movie_collection_repo",
        Path(r"D:\yangzhen\workskill\movie_collection_repo"),
    ]
    for candidate in candidates:
        if candidate and (candidate / ".git").exists():
            return candidate
    return None


def resolve_xlsx(path, repo):
    if path:
        return Path(path)
    selected = configured_xlsx()
    if selected:
        return selected
    installed = {p.resolve() for d in installed_skill_dirs() if (p := d / "examples" / TABLE_NAME).is_file()}
    if len({file_hash(p) for p in installed}) > 1:
        raise SystemExit("不同客户端的收藏表内容不一致；已停止。请比较后通过 --xlsx 指定正式表。")
    candidates = [
        default_skill_dir() / "examples" / TABLE_NAME,
        *sorted(installed),
        repo / TABLE_NAME if repo else None,
    ]
    for candidate in candidates:
        if candidate and candidate.is_file():
            return candidate
    return candidates[0]


def run(repo, *args):
    result = subprocess.run(
        ["git", "-C", str(repo), *args],
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
    )
    if result.returncode:
        raise RuntimeError(f"Git 操作 {args[0]} 失败（退出码 {result.returncode}），请检查仓库状态与网络。")
    return (result.stdout or "").strip()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--xlsx", type=Path, default=None, help="正式收藏表路径；省略时自动定位")
    parser.add_argument("--repo", type=Path, default=None, help="movie-collection 仓库；省略时自动定位")
    parser.add_argument("--remote", default=DEFAULT_REMOTE)
    parser.add_argument("--allow-replace", action="store_true", help="核对过现有仓库表后，允许用指定的本机表替换它")
    parser.add_argument("--show-path", action="store_true", help="只显示选中的正式收藏表路径，不访问 Git 或写入数据")
    parser.add_argument("--message", default="同步影视收藏表")
    args = parser.parse_args()

    repo = args.repo or find_existing_repo() or DEFAULT_REPO
    xlsx = resolve_xlsx(args.xlsx, repo)
    if not xlsx.is_file():
        raise SystemExit(f"找不到正式收藏表：{xlsx}。请先运行 setup_movie_collection.py，或使用 --xlsx 指定路径。")
    if args.show_path:
        print(xlsx.resolve())
        return
    if not (repo / ".git").exists():
        raise SystemExit(f"本地 GitHub 仓库不存在：{repo}。请先运行 setup_movie_collection.py，或使用 --repo 指定路径。")
    if run(repo, "status", "--porcelain"):
        raise SystemExit("本地 movie-collection 仓库有未提交修改，已停止，避免覆盖用户内容。")
    if run(repo, "branch", "--show-current") != "main":
        raise SystemExit("收藏仓库当前不在 main 分支，已停止。")
    expected_remote = remote_identity(args.remote)
    fetch_remote = remote_identity(run(repo, "remote", "get-url", "origin"))
    push_remotes = run(repo, "remote", "get-url", "--push", "--all", "origin").splitlines()
    if fetch_remote != expected_remote or len(push_remotes) != 1 or remote_identity(push_remotes[0]) != expected_remote:
        raise SystemExit("收藏仓库的 origin 拉取或推送目标与预期不一致，已停止；请检查仓库配置和 --remote。")

    destination = repo / xlsx.name
    state_file = Path(run(repo, "rev-parse", "--absolute-git-dir")) / "yang-movie-sync-state.json"
    state = json.loads(state_file.read_text(encoding="utf-8")) if state_file.is_file() else {}
    if not isinstance(state, dict):
        raise SystemExit("收藏表同步记录格式无效，已停止。")
    before_pull = file_hash(destination)
    run(repo, "pull", "--ff-only", "origin", "main")
    after_pull = file_hash(destination)
    if before_pull != after_pull and file_hash(xlsx) != after_pull:
        raise SystemExit("远端收藏表在拉取时发生变化，且与本机表不同；已停止，请先比较并合并。")
    source_hash = file_hash(xlsx)
    baseline = state.get(str(xlsx.resolve()))
    if after_pull is not None and source_hash != after_pull and baseline != after_pull and not args.allow_replace:
        raise SystemExit("仓库表与本机表不同，且没有匹配的同步基线；已停止。请先比较，确认后可使用 --allow-replace。")
    if xlsx.resolve() != destination.resolve():
        shutil.copy2(xlsx, destination)
        if file_hash(destination) != source_hash:
            raise SystemExit("复制时本机表发生变化，已停止；请检查本地仓库后重试。")
    run(repo, "add", "--", xlsx.name)
    staged_check = subprocess.run(["git", "-C", str(repo), "diff", "--cached", "--quiet"])
    if staged_check.returncode == 0:
        ahead = int(run(repo, "rev-list", "--count", "origin/main..main") or 0)
        if ahead:
            run(repo, "push", "origin", "main")
            print("已推送本地待同步提交到 origin。")
        else:
            print(f"未检测到变化，仓库已是最新：{repo}")
        save_baseline(state_file, xlsx, file_hash(destination))
        return
    if staged_check.returncode != 1:
        raise SystemExit("无法检查 Git 暂存区状态。")
    run(repo, "commit", "-m", args.message)
    run(repo, "push", "origin", "main")
    save_baseline(state_file, xlsx, file_hash(destination))
    print(f"已推送到 origin，文件：{xlsx.name}")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError) as exc:
        raise SystemExit(f"同步失败：{exc}")
