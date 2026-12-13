import contextlib
import importlib.util
import io
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills/yang-douban-movie-collector/scripts/setup_movie_collection.py"
spec = importlib.util.spec_from_file_location("movie_setup", SCRIPT)
setup = importlib.util.module_from_spec(spec)
spec.loader.exec_module(setup)


class MovieSetupTests(unittest.TestCase):
    def test_existing_install_and_different_workbook_are_preserved(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            skills = root / "skills"
            collection = root / "collection"
            target = skills / "yang-douban-movie-collector"
            (target / "examples").mkdir(parents=True)
            collection.mkdir()
            local_skill = target / "SKILL.md"
            local_skill.write_text("personal edits", encoding="utf-8")
            local_table = target / "examples" / setup.TABLE_NAME
            local_table.write_bytes(b"local workbook")
            (collection / setup.TABLE_NAME).write_bytes(b"different workbook")

            def fake_clone(url, dest):
                if url == setup.SKILL_REPO:
                    source = dest / "skills" / "yang-douban-movie-collector"
                    source.mkdir(parents=True)
                    (source / "SKILL.md").write_text("repository skill", encoding="utf-8")
                else:
                    self.assertEqual(dest, collection)

            argv = ["setup", "--skills-dir", str(skills), "--collection-dir", str(collection)]
            with patch.object(setup, "clone_or_update", side_effect=fake_clone), patch.object(sys, "argv", argv), contextlib.redirect_stdout(io.StringIO()):
                with self.assertRaisesRegex(RuntimeError, "本机收藏表与仓库副本不同"):
                    setup.main()
            self.assertEqual(local_skill.read_text(encoding="utf-8"), "personal edits")
            self.assertEqual(local_table.read_bytes(), b"local workbook")

    def test_fresh_install_copies_skill_and_workbook(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            skills = root / "skills"
            collection = root / "collection"
            collection.mkdir()
            (collection / setup.TABLE_NAME).write_bytes(b"fixture workbook")
            def fake_clone(url, dest):
                if url == setup.SKILL_REPO:
                    source = dest / "skills" / "yang-douban-movie-collector"
                    source.mkdir(parents=True)
                    (source / "SKILL.md").write_text("skill", encoding="utf-8")
            argv = ["setup", "--skills-dir", str(skills), "--collection-dir", str(collection)]
            with patch.object(setup, "clone_or_update", side_effect=fake_clone), patch.object(sys, "argv", argv), contextlib.redirect_stdout(io.StringIO()):
                setup.main()
            target = skills / "yang-douban-movie-collector"
            self.assertTrue((target / "SKILL.md").is_file())
            self.assertEqual((target / "examples" / setup.TABLE_NAME).read_bytes(), b"fixture workbook")
