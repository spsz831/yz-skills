import json
import contextlib
import importlib.util
import io
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from openpyxl import Workbook, load_workbook

SCRIPT = Path(__file__).resolve().parents[1] / "skills/yang-douban-movie-collector/scripts/append_movie.py"


class MovieWorkflowTests(unittest.TestCase):
    def test_add_and_update_two_links_in_old_workbook(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "collection.xlsx"
            wb = Workbook()
            ws = wb.active
            ws.title = "电影收藏"
            ws.append(["序号", "媒体类型", "电影名称", "年份", "观看状态", "网盘链接", "备注"])
            wb.save(path)
            wb.close()

            item = {"name": "测试影片", "media_type": "电影", "year": 2020,
                    "link": "https://example.org/one", "link2": "https://example.org/two"}
            def run(data, *flags):
                command = [sys.executable, "-X", "utf8", "-B", str(SCRIPT), "--xlsx", str(path),
                           "--json", json.dumps([data], ensure_ascii=False), *flags]
                result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8")
                self.assertEqual(result.returncode, 0, result.stderr)
                return json.loads(result.stdout)
            self.assertTrue(run(item)["ok"])
            self.assertTrue(run({**item, "link2": "https://example.org/updated"}, "--update")["ok"])
            wb = load_workbook(path)
            ws = wb["电影收藏"]
            columns = {cell.value: cell.column for cell in ws[1]}
            self.assertEqual(ws.max_row, 2)
            self.assertEqual(ws.cell(2, columns["网盘链接"]).hyperlink.target, item["link"])
            self.assertEqual(ws.cell(2, columns["网盘链接2"]).hyperlink.target, "https://example.org/updated")
            wb.close()

    def test_missing_series_sheet_fails_without_modifying_workbook(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "collection.xlsx"
            wb = Workbook()
            ws = wb.active
            ws.title = "电影收藏"
            ws.append(["序号", "电影名称", "网盘链接"])
            wb.save(path)
            wb.close()
            before = path.read_bytes()
            item = {"name": "测试剧集", "media_type": "电视剧"}
            result = subprocess.run([sys.executable, "-X", "utf8", "-B", str(SCRIPT), "--xlsx", str(path), "--json", json.dumps([item], ensure_ascii=False)], capture_output=True, text=True, encoding="utf-8")
            self.assertNotEqual(result.returncode, 0)
            response = json.loads(result.stdout)
            self.assertFalse(response["ok"])
            self.assertIn("电视剧收藏", response["error"])
            self.assertEqual(path.read_bytes(), before)

    def test_validation_failure_does_not_replace_original(self):
        spec = importlib.util.spec_from_file_location("movie_append_validation", SCRIPT)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "collection.xlsx"
            wb = Workbook()
            ws = wb.active
            ws.title = "电影收藏"
            ws.append(["序号", "电影名称", "网盘链接"])
            wb.save(path)
            wb.close()
            before = path.read_bytes()
            real_load = module.load_workbook
            def load(candidate, *args, **kwargs):
                if Path(candidate) != path:
                    raise ValueError("simulated validation failure")
                return real_load(candidate, *args, **kwargs)
            item = {"name": "测试电影", "media_type": "电影"}
            argv = ["append_movie.py", "--xlsx", str(path), "--json", json.dumps([item], ensure_ascii=False)]
            output = io.StringIO()
            with patch.object(module, "load_workbook", side_effect=load), patch.object(module.os, "replace") as replace, patch.object(sys, "argv", argv), contextlib.redirect_stdout(output):
                self.assertEqual(module.main(), 1)
            replace.assert_not_called()
            self.assertFalse(json.loads(output.getvalue())["ok"])
            self.assertEqual(path.read_bytes(), before)
