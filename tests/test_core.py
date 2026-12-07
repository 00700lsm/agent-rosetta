import json
import tempfile
import unittest
from pathlib import Path

from agent_rosetta.core import revision, validate_design
from agent_rosetta.init_project import initialize
from agent_rosetta.scanner import scan


class CoreTests(unittest.TestCase):
    def test_init_creates_scaffold_and_preserves_existing_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            initialize(root)
            rail = root / ".harness/governance/principles.md"
            self.assertTrue(rail.is_file())
            rail.write_text("custom\n", encoding="utf-8")
            initialize(root)
            self.assertEqual(rail.read_text(encoding="utf-8"), "custom\n")

    def test_revision_excludes_approval_metadata(self):
        value = {"feature": "demo", "approval": {"status": "draft"}}
        first = revision(value)
        value["approval"] = {"status": "approved", "approved_by": "tester"}
        self.assertEqual(first, revision(value))
        value["feature"] = "changed"
        self.assertNotEqual(first, revision(value))

    def test_ast_scan_extracts_python_symbols_and_imports(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "sample.py").write_text("import os\ndef greet(name: str) -> str:\n    return name\n", encoding="utf-8")
            result = scan(root)
            self.assertTrue(any(x["name"] == "greet" for x in result["symbols"]["items"]))
            self.assertEqual(result["deps"]["imports"][0]["module"], "os")

    def test_design_validation_finds_uncovered_objective(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            initialize(root)
            work = root / ".harness/03_work/w1"
            work.mkdir(parents=True)
            data = {
                "schema_version": "0.1", "work_id": "w1", "feature": "demo",
                "objectives": [{"id": "o1", "description": "demo"}],
                "scenarios": [], "contracts": [], "open_questions": [], "assumptions": [],
                "approval": {"status": "draft"},
            }
            (work / "design_spec.json").write_text(json.dumps(data), encoding="utf-8")
            errors, _, _ = validate_design(root, "w1")
            self.assertTrue(any("not covered" in item for item in errors))


if __name__ == "__main__":
    unittest.main()
