import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from openpyxl import Workbook

SCRIPT = Path(__file__).resolve().parents[1] / "skills/yang-douban-movie-collector/scripts/audit_movie_collection.py"
spec = importlib.util.spec_from_file_location("movie_audit", SCRIPT)
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


class MovieAuditTests(unittest.TestCase):
    def test_malformed_url_is_not_accepted(self):
        self.assertFalse(audit.is_http_url("https://"))
        self.assertFalse(audit.is_http_url("https://example.org:invalid"))
        self.assertFalse(audit.is_http_url("https://example.org/a b"))
        self.assertTrue(audit.is_http_url("https://example.org/path"))

    def test_cli_reports_missing_series_sheet_without_network(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "collection.xlsx"
            wb = Workbook()
            wb.active.title = "电影收藏"
            wb.active.append(["电影名称"])
            wb.save(path)
            wb.close()
            result = subprocess.run([sys.executable, "-X", "utf8", "-B", str(SCRIPT), "--xlsx", str(path)], capture_output=True, text=True, encoding="utf-8", check=True)
            report = json.loads(result.stdout)
            self.assertEqual(report["available_sheets"], ["电影收藏"])
            self.assertEqual(report["missing_sheets"], ["电视剧收藏"])
            self.assertFalse(report["check_links"])

    def test_second_link_counts_and_invalid_format_is_checked_offline(self):
        wb = Workbook()
        ws = wb.active
        ws.title = "电影收藏"
        ws.append(["电影名称", "网盘链接", "网盘链接2", "豆瓣链接"])
        ws.append(["示例电影", None, "invalid link", "https://example.org/movie"])
        with patch.object(audit, "url_status", side_effect=AssertionError("offline audit made network request")):
            result = audit.audit_sheet(ws, check_links=False, timeout=1)
        self.assertEqual(len(result["missing_link"]), 0)
        self.assertEqual(len(result["invalid_links"]), 1)
        self.assertEqual(result["invalid_links"][0]["field"], "link2")
        self.assertEqual(result["dead_links"], [])
        wb.close()

    def test_online_audit_checks_second_link_and_distinguishes_invalid(self):
        wb = Workbook()
        ws = wb.active
        ws.title = "电影收藏"
        ws.append(["电影名称", "网盘链接", "网盘链接2", "豆瓣链接"])
        ws.append(["示例电影", "invalid", "https://example.org/second", None])
        with patch.object(audit, "url_status", return_value={"ok": False, "status": 404}) as request:
            result = audit.audit_sheet(ws, check_links=True, timeout=1)
        request.assert_called_once_with("https://example.org/second", 1)
        self.assertEqual(result["invalid_links"][0]["field"], "link")
        self.assertEqual(result["dead_links"][0]["field"], "link2")
        wb.close()
