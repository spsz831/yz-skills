import contextlib
import importlib.util
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "validate_skills.py"
spec = importlib.util.spec_from_file_location("validate_skills", SCRIPT)
validator = importlib.util.module_from_spec(spec)
spec.loader.exec_module(validator)


class ValidateTests(unittest.TestCase):
    def test_reports_missing_inline_resource_and_agent_name(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "skills"
            skill = root / "yang-demo"
            (skill / "agents").mkdir(parents=True)
            (skill / "SKILL.md").write_text('---\nname: yang-demo\ndescription: demo\n---\nRead `references/missing.md`.\n', encoding="utf-8")
            (skill / "agents" / "openai.yaml").write_text('interface:\n  default_prompt: "Use $wrong"\n', encoding="utf-8")
            (root.parent / "README.md").write_text('[demo](skills/yang-demo/)\n', encoding="utf-8")
            output = io.StringIO()
            with patch.object(validator, "ROOT", root), contextlib.redirect_stdout(output):
                self.assertEqual(validator.main(), 1)
            self.assertIn("references/missing.md", output.getvalue())
            self.assertIn("openai.yaml", output.getvalue())


if __name__ == "__main__":
    unittest.main()
