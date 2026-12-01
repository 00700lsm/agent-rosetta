import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from agent_rosetta.scaffold import initialize


class ScaffoldTest(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)

    def test_initializes_at_root_of_repository_without_commits(self):
        subdirectory = self.root / "src"
        subdirectory.mkdir()

        root, statuses = initialize(subdirectory)

        self.assertEqual(root, self.root)
        self.assertEqual(set(statuses.values()), {"created"})
        self.assertIn("rosetta verify", (root / "AGENTS.md").read_text(encoding="utf-8"))
        self.assertTrue((root / ".rosetta/task-template.md").is_file())
        plan = json.loads((root / ".rosetta/verify.json").read_text(encoding="utf-8"))
        self.assertEqual(plan["checks"], {})
        self.assertFalse((subdirectory / "AGENTS.md").exists())

    def test_preserves_existing_configuration_and_adds_rules_once(self):
        original = b"# Project rules\r\n\r\nUse the existing project commands.\r\n"
        agents = self.root / "AGENTS.md"
        agents.write_bytes(original)
        settings = self.root / ".rosetta"
        settings.mkdir()
        custom = {"checks": {"test": ["project-test"]}}
        plan = settings / "verify.json"
        plan.write_text(json.dumps(custom), encoding="utf-8")
        task_template = settings / "task-template.md"
        task_template.write_bytes(b"My template\n")

        _, first = initialize(self.root)
        updated = agents.read_bytes()
        _, second = initialize(self.root)

        self.assertEqual(first["AGENTS.md"], "updated")
        self.assertEqual(set(second.values()), {"kept"})
        self.assertTrue(updated.startswith(original))
        self.assertEqual(updated.count(b"<!-- rosetta:begin -->"), 1)
        self.assertEqual(agents.read_bytes(), updated)
        self.assertEqual(json.loads(plan.read_text(encoding="utf-8")), custom)
        self.assertEqual(task_template.read_bytes(), b"My template\n")
