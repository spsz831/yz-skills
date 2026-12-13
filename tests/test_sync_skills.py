import contextlib
import importlib.util
import io
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "sync_skills.py"
spec = importlib.util.spec_from_file_location("sync_skills", SCRIPT)
sync = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sync)


class SyncTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.source = self.root / "source"
        self.skill = self.source / "yang-demo"
        self.skill.mkdir(parents=True)
        (self.skill / "SKILL.md").write_text("version one", encoding="utf-8")
        self.agents = self.root / "agents"
        self.claude = self.root / "claude"
        self.state = self.root / "state"

    def run_sync(self, *args):
        argv = ["sync_skills.py", *args, "--agents-dir", str(self.agents),
                "--claude-dir", str(self.claude), "--state-dir", str(self.state)]
        with patch.object(sync, "SOURCE", self.source), patch.object(sys, "argv", argv), contextlib.redirect_stdout(io.StringIO()):
            return sync.main()

    def test_preview_and_incremental_update_preserves_extra(self):
        self.assertEqual(self.run_sync("sync"), 0)
        self.assertFalse(self.agents.exists())
        self.assertEqual(self.run_sync("sync", "--apply"), 0)
        extra = self.agents / "yang-demo" / "personal.xlsx"
        extra.write_bytes(b"personal data")
        (self.skill / "SKILL.md").write_text("version two", encoding="utf-8")
        self.assertEqual(self.run_sync("sync", "--apply"), 0)
        self.assertEqual((self.agents / "yang-demo" / "SKILL.md").read_text(), "version two")
        self.assertEqual(extra.read_bytes(), b"personal data")
        self.assertEqual((self.claude / "yang-demo" / "SKILL.md").read_text(), "version two")

    def test_conflict_prevents_all_writes(self):
        self.assertEqual(self.run_sync("sync", "--apply"), 0)
        local = self.agents / "yang-demo" / "SKILL.md"
        local.write_text("local edit", encoding="utf-8")
        (self.skill / "SKILL.md").write_text("upstream edit", encoding="utf-8")
        self.assertEqual(self.run_sync("sync", "--apply"), 1)
        self.assertEqual(local.read_text(), "local edit")
        self.assertEqual((self.claude / "yang-demo" / "SKILL.md").read_text(), "version one")

    def test_untracked_existing_file_is_not_overwritten(self):
        target = self.agents / "yang-demo"
        target.mkdir(parents=True)
        (target / "SKILL.md").write_text("unknown local", encoding="utf-8")
        self.assertEqual(self.run_sync("sync", "--apply"), 1)
        self.assertFalse(self.claude.exists())
        self.assertEqual((target / "SKILL.md").read_text(), "unknown local")

    def test_retry_after_partial_failure(self):
        self.assertEqual(self.run_sync("sync", "--apply"), 0)
        (self.skill / "SKILL.md").write_text("new version", encoding="utf-8")
        writer = sync.atomic_write
        calls = 0

        def fail_second(path, data):
            nonlocal calls
            calls += 1
            if calls == 2:
                raise OSError("simulated write failure")
            writer(path, data)

        with patch.object(sync, "atomic_write", side_effect=fail_second):
            with self.assertRaises(OSError):
                self.run_sync("sync", "--apply")
        self.assertEqual(self.run_sync("sync", "--apply"), 0)
        self.assertEqual((self.agents / "yang-demo" / "SKILL.md").read_text(), "new version")
        self.assertEqual((self.claude / "yang-demo" / "SKILL.md").read_text(), "new version")

    def test_removed_upstream_files_are_retained(self):
        removed = self.skill / "old.txt"
        removed.write_text("old", encoding="utf-8")
        self.assertEqual(self.run_sync("sync", "--apply"), 0)
        removed.unlink()
        self.assertEqual(self.run_sync("sync", "--apply"), 0)
        self.assertEqual((self.agents / "yang-demo" / "old.txt").read_text(), "old")

    def test_diff_reports_text_without_writing(self):
        self.assertEqual(self.run_sync("sync", "--apply"), 0)
        local = self.agents / "yang-demo" / "SKILL.md"
        local.write_text("local change", encoding="utf-8")
        output = io.StringIO()
        argv = ["sync_skills.py", "status", "--target", "agents", "--diff", "--agents-dir", str(self.agents), "--state-dir", str(self.state)]
        with patch.object(sync, "SOURCE", self.source), patch.object(sys, "argv", argv), contextlib.redirect_stdout(output):
            self.assertEqual(sync.main(), 1)
        self.assertIn("-local change", output.getvalue())
        self.assertIn("+version one", output.getvalue())
        self.assertEqual(local.read_text(), "local change")

    def test_reparse_point_detection(self):
        class FakeStat:
            st_mode = 0o040755
            st_file_attributes = 0x400
        with patch.object(Path, "lstat", return_value=FakeStat()):
            self.assertTrue(sync.is_link_or_reparse(self.root))

    def test_linked_destination_is_rejected_before_writing(self):
        external = self.root / "external"
        external.mkdir()
        self.agents.mkdir()
        link = self.agents / "yang-demo"
        try:
            link.symlink_to(external, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("当前系统不允许创建测试链接")
        with self.assertRaisesRegex(ValueError, "链接或重解析点"):
            self.run_sync("sync", "--apply")
        self.assertEqual(list(external.iterdir()), [])
        self.assertFalse(self.claude.exists())

    def test_target_inside_source_is_rejected(self):
        self.agents = self.source / "nested"
        with self.assertRaisesRegex(ValueError, "源目录"):
            self.run_sync("sync", "--apply")

    def test_warns_about_divergent_personal_copies_without_modifying_them(self):
        self.assertEqual(self.run_sync("sync", "--apply"), 0)
        first = self.agents / "yang-demo" / "private.xlsx"
        second = self.claude / "yang-demo" / "private.xlsx"
        first.write_bytes(b"one")
        second.write_bytes(b"two")
        output = io.StringIO()
        argv = ["sync_skills.py", "status", "--agents-dir", str(self.agents), "--claude-dir", str(self.claude), "--state-dir", str(self.state)]
        with patch.object(sync, "SOURCE", self.source), patch.object(sys, "argv", argv), contextlib.redirect_stdout(output):
            self.assertEqual(sync.main(), 0)
        self.assertIn("跨客户端内容不同", output.getvalue())
        self.assertEqual(first.read_bytes(), b"one")
        self.assertEqual(second.read_bytes(), b"two")


if __name__ == "__main__":
    unittest.main()
