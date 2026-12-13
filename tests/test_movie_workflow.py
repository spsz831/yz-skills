import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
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
