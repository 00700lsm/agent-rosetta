import re
import tempfile
import unittest
from pathlib import Path

from agent_rosetta import __version__
from agent_rosetta.init_project import initialize
from agent_rosetta.scanner import scan, write_scan


class CoreTests(unittest.TestCase):
    def test_init_creates_new_scaffold_without_legacy_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            initialize(root)
            self.assertTrue((root / ".harness/governance/principles.md").is_file())
            self.assertTrue((root / ".harness/specifications/behavior/README.md").is_file())
            self.assertTrue((root / ".harness/work/README.md").is_file())
            for legacy in ("01_specs", "01_domains", "02_generated", "03_work"):
                self.assertFalse((root / ".harness" / legacy).exists())


    def test_init_does_not_migrate_existing_legacy_artifacts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            old_work = root / ".harness/03_work/old-task"
            old_work.mkdir(parents=True)
            (old_work / "design_spec.json").write_text('{"approval":{"status":"approved"}}', encoding="utf-8")
            initialize(root)
            self.assertTrue((old_work / "design_spec.json").is_file())
            self.assertFalse((root / ".harness/work/old-task").exists())

    def test_init_preserves_user_owned_governance_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            initialize(root)
            path = root / ".harness/governance/principles.md"
            path.write_text("custom\n", encoding="utf-8")
            initialize(root)
            self.assertEqual(path.read_text(encoding="utf-8"), "custom\n")

    def test_ast_scan_extracts_python_symbols_and_imports(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "sample.py").write_text("import os\ndef greet(name: str) -> str:\n    return name\n", encoding="utf-8")
            result = scan(root)
            self.assertTrue(any(x["name"] == "greet" for x in result["symbols"]["items"]))
            self.assertEqual(result["deps"]["imports"][0]["module"], "os")

    def test_write_scan_outputs_to_generated_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            initialize(root)
            (root / "sample.py").write_text("def hello():\n    return 1\n", encoding="utf-8")
            paths = write_scan(root)
            self.assertEqual(len(paths), 3)
            for path in paths:
                self.assertEqual(path.parent, root / ".harness" / "generated")
            self.assertFalse((root / ".harness" / "02_generated").exists())

    def test_package_version_matches_pyproject(self):
        pyproject = Path(__file__).resolve().parents[1] / "pyproject.toml"
        match = re.search(r'(?m)^version\s*=\s*"([^"]+)"$', pyproject.read_text(encoding="utf-8"))
        self.assertIsNotNone(match)
        self.assertEqual(__version__, match.group(1))


if __name__ == "__main__":
    unittest.main()
