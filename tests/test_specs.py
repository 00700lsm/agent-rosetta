import tempfile
import unittest
from pathlib import Path

from agent_rosetta.core import validate_impact
from agent_rosetta.init_project import initialize
from agent_rosetta.specs import build_graph, dependent_specs, write_graph


class SpecificationGraphTests(unittest.TestCase):
    def _spec(self, root: Path, folder: str, spec_id: str, spec_type: str, depends_on=None):
        path = root / ".harness/specifications" / folder / f"{spec_id.split('.')[-1]}.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        dependencies = depends_on or []
        refs = "\n".join(f"  - {item}" for item in dependencies)
        path.write_text(
            "---\n"
            f"id: {spec_id}\n"
            f"type: {spec_type}\n"
            "status: approved\n"
            "version: 1\n" +
            (f"depends_on:\n{refs}\n" if refs else "depends_on: []\n") +
            "references: []\n" +
            "implements: []\n" +
            "verifies: []\n" +
            "---\n\n# " + spec_id + "\n",
            encoding="utf-8",
        )
        return path

    def test_init_creates_specification_first_scaffold(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            initialize(root)
            self.assertTrue((root / ".harness/governance/principles.md").is_file())
            self.assertTrue((root / ".harness/specifications/behavior/README.md").is_file())
            self.assertTrue((root / ".harness/graph/README.md").is_file())
            self.assertFalse((root / ".harness/01_domains").exists())

    def test_graph_resolves_dependencies_and_generates_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            initialize(root)
            self._spec(root, "requirements", "requirements.auth.login", "requirements")
            self._spec(root, "behavior", "behavior.auth.login", "behavior",
                       ["requirements.auth.login"])
            graph, errors, warnings = build_graph(root)
            self.assertEqual(errors, [])
            self.assertEqual(warnings, [])
            self.assertIn(
                {"from": "requirements.auth.login", "to": "behavior.auth.login", "type": "depends_on"},
                graph["edges"],
            )
            path, errors, _ = write_graph(root)
            self.assertEqual(errors, [])
            self.assertTrue(path.is_file())
            self.assertEqual(dependent_specs(root, "requirements.auth.login"), ["behavior.auth.login"])

    def test_graph_rejects_dependency_cycles(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            initialize(root)
            self._spec(root, "requirements", "requirements.a", "requirements",
                       ["behavior.b"])
            self._spec(root, "behavior", "behavior.b", "behavior",
                       ["requirements.a"])
            _, errors, _ = build_graph(root)
            self.assertTrue(any("cycle detected" in error for error in errors))

    def test_graph_rejects_unknown_references(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            initialize(root)
            self._spec(root, "behavior", "behavior.auth.login", "behavior",
                       ["requirements.missing"])
            _, errors, _ = build_graph(root)
            self.assertTrue(any("unknown specification" in error for error in errors))


    def test_impact_requires_approved_specs_and_rejects_legacy_fields(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            initialize(root)
            self._spec(root, "requirements", "requirements.auth.login", "requirements")
            self._spec(root, "behavior", "behavior.auth.login", "behavior",
                       ["requirements.auth.login"])
            work = root / ".harness/work/login-flow"
            work.mkdir(parents=True)
            (work / "impact_brief.json").write_text(
                '{"schema_version":"1.0","work_id":"login-flow",'
                '"spec_ids":["behavior.auth.login"],"targets":[],"excluded":[]}',
                encoding="utf-8",
            )
            errors, _ = validate_impact(root, "login-flow")
            self.assertEqual(errors, [])
            impact_path = work / "impact_brief.json"
            impact_path.write_text(
                '{"schema_version":"1.0","work_id":"login-flow",'
                '"spec_ids":["behavior.auth.login"],"specs":[],"targets":[],"excluded":[]}',
                encoding="utf-8",
            )
            errors, _ = validate_impact(root, "login-flow")
            self.assertTrue(any("Unsupported impact brief field" in error for error in errors))


if __name__ == "__main__":
    unittest.main()
