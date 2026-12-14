import contextlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / "skills/yang-douban-movie-collector/scripts/sync_movie_collection.py"
spec = importlib.util.spec_from_file_location("movie_sync", SCRIPT)
sync = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sync)


def git(*args, cwd=None):
    result = subprocess.run(["git", *map(str, args)], cwd=cwd, capture_output=True, text=True, encoding="utf-8")
    if result.returncode:
        raise AssertionError(result.stderr)
    return result.stdout.strip()


class MovieSyncTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.remote = self.root / "remote.git"
        self.repo = self.root / "repo"
        self.repo.mkdir()
        git("init", "--bare", "--initial-branch=main", self.remote)
        git("init", "--initial-branch=main", cwd=self.repo)
        git("config", "user.name", "Test", cwd=self.repo)
        git("config", "user.email", "test@example.invalid", cwd=self.repo)
        git("remote", "add", "origin", self.remote, cwd=self.repo)
        (self.repo / sync.TABLE_NAME).write_bytes(b"original")
        git("add", sync.TABLE_NAME, cwd=self.repo)
        git("commit", "-m", "initial", cwd=self.repo)
        git("push", "-u", "origin", "main", cwd=self.repo)
        self.skill = self.root / "skill"
        (self.skill / "examples").mkdir(parents=True)
        self.table = self.skill / "examples" / sync.TABLE_NAME
        self.table.write_bytes(b"local update")

    def execute(self, *extra):
        args = ["sync", "--repo", str(self.repo), "--remote", str(self.remote), *extra]
        output = io.StringIO()
        with patch.object(sync, "configured_xlsx", return_value=None), patch.object(sync, "default_skill_dir", return_value=self.skill), patch.object(sync, "installed_skill_dirs", return_value=[self.skill]), patch.object(sys, "argv", args), contextlib.redirect_stdout(output):
            sync.main()
        return output.getvalue()

    def test_auto_path_sync_pushes_to_verified_local_origin(self):
        self.table.write_bytes(b"original")
        self.assertIn("未检测到变化", self.execute())
        self.table.write_bytes(b"local update")
        output = self.execute()
        self.assertIn("已推送到 origin", output)
        self.assertEqual((self.repo / sync.TABLE_NAME).read_bytes(), b"local update")
        result = subprocess.run(["git", "--git-dir", str(self.remote), "show", "main:" + sync.TABLE_NAME], capture_output=True, check=True)
        self.assertEqual(result.stdout, b"local update")

    def test_initial_divergence_requires_explicit_replacement(self):
        with self.assertRaisesRegex(SystemExit, "没有匹配的同步基线"):
            self.execute()
        self.assertEqual((self.repo / sync.TABLE_NAME).read_bytes(), b"original")
        self.assertIn("已推送到 origin", self.execute("--allow-replace"))

    def test_already_updated_repo_requires_explicit_replacement(self):
        other = self.root / "other"
        git("clone", self.remote, other)
        git("config", "user.name", "Other", cwd=other)
        git("config", "user.email", "other@example.invalid", cwd=other)
        (other / sync.TABLE_NAME).write_bytes(b"new remote")
        git("add", sync.TABLE_NAME, cwd=other)
        git("commit", "-m", "update", cwd=other)
        git("push", "origin", "main", cwd=other)
        git("pull", "--ff-only", "origin", "main", cwd=self.repo)
        with self.assertRaisesRegex(SystemExit, "没有匹配的同步基线"):
            self.execute()
        self.assertEqual((self.repo / sync.TABLE_NAME).read_bytes(), b"new remote")

    def test_changed_remote_table_is_not_overwritten(self):
        other = self.root / "other"
        git("clone", self.remote, other)
        git("config", "user.name", "Other", cwd=other)
        git("config", "user.email", "other@example.invalid", cwd=other)
        (other / sync.TABLE_NAME).write_bytes(b"remote update")
        git("add", sync.TABLE_NAME, cwd=other)
        git("commit", "-m", "remote update", cwd=other)
        git("push", "origin", "main", cwd=other)
        with self.assertRaisesRegex(SystemExit, "远端收藏表在拉取时发生变化"):
            self.execute()
        self.assertEqual(self.table.read_bytes(), b"local update")
        self.assertEqual((self.repo / sync.TABLE_NAME).read_bytes(), b"remote update")

    def test_wrong_origin_is_rejected_before_pull(self):
        git("remote", "set-url", "--push", "origin", self.root / "unexpected.git", cwd=self.repo)
        with self.assertRaisesRegex(SystemExit, "拉取或推送目标与预期不一致"):
            self.execute()
        self.assertEqual((self.repo / sync.TABLE_NAME).read_bytes(), b"original")

    def test_divergent_client_copies_require_explicit_choice(self):
        other_skill = self.root / "other-skill"
        (other_skill / "examples").mkdir(parents=True)
        other = other_skill / "examples" / sync.TABLE_NAME
        other.write_bytes(b"different copy")
        with patch.object(sync, "configured_xlsx", return_value=None), patch.object(sync, "installed_skill_dirs", return_value=[self.skill, other_skill]):
            with self.assertRaisesRegex(SystemExit, "内容不一致"):
                sync.resolve_xlsx(None, self.repo)
            self.assertEqual(sync.resolve_xlsx(other, self.repo), other)

    def test_repository_file_can_be_used_directly(self):
        output = self.execute("--xlsx", str(self.repo / sync.TABLE_NAME))
        self.assertIn("未检测到变化", output)

    def test_shared_config_selects_formal_table_despite_different_backup(self):
        other_skill = self.root / "other-skill"
        (other_skill / "examples").mkdir(parents=True)
        backup = other_skill / "examples" / sync.TABLE_NAME
        backup.write_bytes(b"old backup")
        config = self.root / "shared.json"
        config.write_text(json.dumps({"xlsx": str(self.table)}), encoding="utf-8")
        with patch.object(sync, "shared_config_path", return_value=config), patch.object(sync, "installed_skill_dirs", return_value=[self.skill, other_skill]):
            self.assertEqual(sync.resolve_xlsx(None, self.repo), self.table)
            self.assertEqual(sync.resolve_xlsx(backup, self.repo), backup)
        self.assertEqual(backup.read_bytes(), b"old backup")

    def test_missing_configured_table_does_not_fall_back_to_backup(self):
        config = self.root / "shared.json"
        config.write_text(json.dumps({"xlsx": str(self.root / "missing.xlsx")}), encoding="utf-8")
        with patch.object(sync, "shared_config_path", return_value=config):
            with self.assertRaisesRegex(ValueError, "正式收藏表不存在"):
                sync.resolve_xlsx(None, self.repo)

    def test_show_path_is_read_only_without_git(self):
        output = io.StringIO()
        config = self.root / "shared.json"
        config.write_text(json.dumps({"xlsx": str(self.table)}), encoding="utf-8")
        with patch.object(sync, "shared_config_path", return_value=config), patch.object(sync, "run", side_effect=AssertionError("Git should not run")), patch.object(sys, "argv", ["sync", "--show-path"]), contextlib.redirect_stdout(output):
            sync.main()
        self.assertEqual(output.getvalue().strip(), str(self.table.resolve()))

    def test_remote_identity_accepts_github_https_and_ssh_but_not_other_schemes(self):
        expected = sync.remote_identity("https://github.com/example/collection.git")
        self.assertEqual(expected, sync.remote_identity("git@github.com:example/collection.git"))
        self.assertEqual(expected, sync.remote_identity("ssh://git@github.com/example/collection"))
        self.assertNotEqual(expected, sync.remote_identity("https://github.com:8443/example/collection.git"))
        with self.assertRaises(ValueError):
            sync.remote_identity("git://github.com/example/collection.git")
