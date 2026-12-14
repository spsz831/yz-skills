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
    def test_null_name_is_skipped_without_modifying_workbook(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "collection.xlsx"
            wb = Workbook()
            ws = wb.active
            ws.title = "电影收藏"
            ws.append(["序号", "电影名称", "网盘链接"])
            wb.save(path)
            wb.close()
            before = path.read_bytes()
            item = {"name": None, "media_type": "电影"}
            result = subprocess.run([sys.executable, "-X", "utf8", "-B", str(SCRIPT), "--xlsx", str(path), "--json", json.dumps([item], ensure_ascii=False)], capture_output=True, text=True, encoding="utf-8", check=True)
            response = json.loads(result.stdout)
            self.assertEqual(response["status"], "no_changes")
            self.assertEqual(response["skipped"][0]["reason"], "缺少电影名")
            self.assertEqual(path.read_bytes(), before)

    def test_null_douban_id_is_not_written_as_text(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "collection.xlsx"
            wb = Workbook()
            ws = wb.active
            ws.title = "电影收藏"
            ws.append(["序号", "电影名称", "网盘链接", "豆瓣ID"])
            wb.save(path)
            wb.close()
            item = {"name": "示例电影", "media_type": "电影", "douban_id": None}
            subprocess.run([sys.executable, "-X", "utf8", "-B", str(SCRIPT), "--xlsx", str(path), "--json", json.dumps([item], ensure_ascii=False)], capture_output=True, text=True, encoding="utf-8", check=True)
            wb = load_workbook(path, read_only=True)
            try:
                ws = wb["电影收藏"]
                header = {cell.value: cell.column for cell in ws[1]}
                self.assertIsNone(ws.cell(2, header["豆瓣ID"]).value)
            finally:
                wb.close()

    def test_only_duplicate_entries_leave_workbook_byte_identical(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "collection.xlsx"
            wb = Workbook()
            ws = wb.active
            ws.title = "电影收藏"
            ws.append(["序号", "电影名称", "网盘链接"])
            ws.append([1, "测试影片", "https://example.org/old"])
            wb.save(path)
            wb.close()
            before = path.read_bytes()
            item = {"name": "测试影片", "media_type": "电影", "link2": "https://example.org/new"}
            result = subprocess.run([sys.executable, "-X", "utf8", "-B", str(SCRIPT), "--xlsx", str(path), "--json", json.dumps([item], ensure_ascii=False), "--no-schema"], capture_output=True, text=True, encoding="utf-8", check=True)
            response = json.loads(result.stdout)
            self.assertTrue(response["ok"])
            self.assertEqual(response["status"], "no_changes")
            self.assertEqual(len(response["skipped"]), 1)
            self.assertIsNone(response["saved_to"])
            self.assertEqual(path.read_bytes(), before)

    def test_duplicate_douban_id_never_picks_an_arbitrary_row(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "collection.xlsx"
            wb = Workbook()
            ws = wb.active
            ws.title = "电影收藏"
            ws.append(["序号", "电影名称", "网盘链接", "豆瓣ID"])
            ws.append([1, "旧条目一", "https://example.org/one", "12345"])
            ws.append([2, "旧条目二", "https://example.org/two", "12345"])
            wb.save(path)
            wb.close()
            before = path.read_bytes()
            item = {"name": "指定影片", "media_type": "电影", "douban_id": "12345", "link": "https://example.org/new"}
            result = subprocess.run([sys.executable, "-X", "utf8", "-B", str(SCRIPT), "--xlsx", str(path), "--json", json.dumps([item], ensure_ascii=False), "--update"], capture_output=True, text=True, encoding="utf-8", check=True)
            response = json.loads(result.stdout)
            self.assertEqual(response["status"], "no_changes")
            self.assertIn("重复豆瓣 ID", response["skipped"][0]["reason"])
            self.assertEqual(path.read_bytes(), before)

    def test_no_schema_rejects_needed_second_link_without_saving(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "collection.xlsx"
            wb = Workbook()
            ws = wb.active
            ws.title = "电影收藏"
            ws.append(["序号", "电影名称", "网盘链接"])
            wb.save(path)
            wb.close()
            before = path.read_bytes()
            item = {"name": "新影片", "media_type": "电影", "link2": "https://example.org/two"}
            result = subprocess.run([sys.executable, "-X", "utf8", "-B", str(SCRIPT), "--xlsx", str(path), "--json", json.dumps([item], ensure_ascii=False), "--no-schema"], capture_output=True, text=True, encoding="utf-8")
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("网盘链接2", result.stderr)
            self.assertEqual(path.read_bytes(), before)

    def test_batch_skips_duplicate_and_adds_new_entry(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "collection.xlsx"
            wb = Workbook()
            ws = wb.active
            ws.title = "电影收藏"
            ws.append(["序号", "电影名称", "网盘链接"])
            ws.append([1, "旧影片", "https://example.org/old"])
            wb.save(path)
            wb.close()
            items = [{"name": "旧影片", "media_type": "电影"}, {"name": "新影片", "media_type": "电影"}]
            result = subprocess.run([sys.executable, "-X", "utf8", "-B", str(SCRIPT), "--xlsx", str(path), "--json", json.dumps(items, ensure_ascii=False)], capture_output=True, text=True, encoding="utf-8", check=True)
            response = json.loads(result.stdout)
            self.assertEqual(len(response["skipped"]), 1)
            self.assertEqual(len(response["written"]), 1)
            wb = load_workbook(path, read_only=True)
            try:
                self.assertEqual(wb["电影收藏"].cell(3, 2).value, "新影片")
            finally:
                wb.close()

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
