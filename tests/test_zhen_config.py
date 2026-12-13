import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills/yang-zhen-fmt/scripts/generate-image.ps1"
REFERENCE = ROOT / "skills/yang-cover/assets/poses/computer.png"


@unittest.skipUnless(os.name == "nt" and shutil.which("powershell"), "需要 Windows PowerShell")
class IllustrationConfigTests(unittest.TestCase):
    def test_prompt_only_uses_external_config_and_explicit_output_override(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            personal = root / "personal"
            override = root / "override"
            config = root / "local.json"
            config.write_text(json.dumps({"outputRoot": str(personal), "defaultReferenceImage": str(REFERENCE)}), encoding="utf-8")
            env = dict(os.environ, ZHEN_FMT_CONFIG=str(config))
            env.pop("ZHEN_FMT_OUTPUT_ROOT", None)
            cmd = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(SCRIPT),
                   "-Request", "quiet rainy street", "-PromptOnly", "-SaveDebugArtifacts", "-Variants", "1"]
            def run(extra):
                result = subprocess.run(cmd + extra, capture_output=True, check=True, env=env)
                return json.loads(result.stdout.decode("utf-8-sig"))
            first = run([])
            self.assertEqual(first["ReferenceImage"], str(REFERENCE))
            self.assertTrue(Path(first["PromptFile"]).is_relative_to(personal))
            second = run(["-OutputRoot", str(override)])
            self.assertTrue(Path(second["PromptFile"]).is_relative_to(override))
            self.assertTrue(Path(second["PromptFile"]).is_file())

    def test_render_without_reference_stops_before_model_call(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            config = root / "local.json"
            config.write_text("{}", encoding="utf-8")
            env = dict(os.environ, ZHEN_FMT_CONFIG=str(config))
            command = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(SCRIPT),
                       "-Request", "quiet rainy street", "-ConfirmPromptChoice", "1", "-OutputRoot", str(root), "-Variants", "1"]
            result = subprocess.run(command, capture_output=True, env=env)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(b"reference image is required", result.stderr.lower())

    def test_missing_explicit_config_reports_error(self):
        with tempfile.TemporaryDirectory() as td:
            config = Path(td) / "missing.json"
            env = dict(os.environ, ZHEN_FMT_CONFIG=str(config))
            command = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(SCRIPT),
                       "-Request", "quiet rainy street", "-PromptOnly"]
            result = subprocess.run(command, capture_output=True, env=env)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(b"ZHEN_FMT_CONFIG", result.stderr)
