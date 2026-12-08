import json
import tempfile
import unittest
from pathlib import Path

from agent_rosetta.agent_setup import install_agents, install_local_cli, update_agents
from agent_rosetta.init_project import initialize


class AgentSetupTests(unittest.TestCase):
    def test_install_creates_shared_and_selected_agent_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            initialize(root)
            result = install_agents(root, "claude,cursor,codex")
            self.assertEqual(result["conflicts"], 0)
            self.assertTrue((root / "AGENTS.md").is_file())
            self.assertTrue((root / ".agents/skills/rosetta/SKILL.md").is_file())
            for ref in ("judgment.md", "implementation.md", "reverse-bdd.md", "advocatus.md"):
                self.assertTrue((root / ".agents/skills/rosetta/references" / ref).is_file())
            skill = (root / ".agents/skills/rosetta/SKILL.md").read_text(encoding="utf-8")
            self.assertIn("/rosetta start", skill)
            self.assertIn("/rosetta blind", skill)
            self.assertIn("/rosetta prosecute", skill)
            self.assertIn("/rosetta precedent", skill)
            self.assertIn(".rosetta/.venv/bin/rosetta", skill)
            rosetta_gitignore = (root / ".rosetta/.gitignore").read_text(encoding="utf-8")
            self.assertIn(".venv/", rosetta_gitignore)
            self.assertTrue((root / ".claude/skills/rosetta/SKILL.md").is_file())
            self.assertTrue((root / ".claude/skills/rosetta/references/advocatus.md").is_file())
            self.assertTrue((root / ".cursor/rules/rosetta.mdc").is_file())
            self.assertTrue((root / ".cursor/skills/rosetta/references/reverse-bdd.md").is_file())
            self.assertFalse((root / "GEMINI.md").exists())

    def test_existing_instruction_file_is_preserved_and_managed_block_appended(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            initialize(root)
            original = "# My project\n\nDo not change this.\n"
            (root / "AGENTS.md").write_text(original, encoding="utf-8")
            install_agents(root, "generic")
            updated = (root / "AGENTS.md").read_text(encoding="utf-8")
            self.assertTrue(updated.startswith(original))
            self.assertIn("Rosetta Disputatio", updated)

    def test_update_preserves_user_edited_managed_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            initialize(root)
            install_agents(root, "generic")
            path = root / ".agents/skills/rosetta/SKILL.md"
            path.write_text(path.read_text(encoding="utf-8") + "\n# local edit\n", encoding="utf-8")
            result = update_agents(root)
            self.assertEqual(result["conflicts"], 1)
            self.assertIn("# local edit", path.read_text(encoding="utf-8"))

    def test_update_never_conflicts_with_growing_precedents_or_heat(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            initialize(root)
            install_agents(root, "generic")
            (root / ".rosetta/precedents.md").write_text("## 판례 #001 [비약의 오류] (2026-12-08)\n", encoding="utf-8")
            result = update_agents(root)
            self.assertEqual(result["conflicts"], 0)
            self.assertIn("판례 #001", (root / ".rosetta/precedents.md").read_text(encoding="utf-8"))

    def test_dry_run_does_not_write_files_or_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".rosetta").mkdir()
            result = install_agents(root, "generic", dry_run=True)
            self.assertGreater(result["installed"], 0)
            self.assertFalse((root / "AGENTS.md").exists())
            self.assertFalse((root / ".rosetta/agent-install.json").exists())

    def test_removed_managed_file_is_not_recreated(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            initialize(root)
            install_agents(root, "generic")
            path = root / ".agents/skills/rosetta/SKILL.md"
            path.unlink()
            result = update_agents(root)
            self.assertTrue(any(
                item["path"] == ".agents/skills/rosetta/SKILL.md" and item["action"] == "ABSENT"
                for item in result["actions"]
            ))
            self.assertFalse(path.exists())

    def test_removed_managed_block_is_not_recreated(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            initialize(root)
            install_agents(root, "generic")
            path = root / "AGENTS.md"
            path.write_text("# project instructions\n", encoding="utf-8")
            result = update_agents(root)
            self.assertTrue(any(
                item["path"] == "AGENTS.md" and item["action"] == "ABSENT"
                for item in result["actions"]
            ))
            self.assertEqual(path.read_text(encoding="utf-8"), "# project instructions\n")

    def test_init_rejects_symlinked_rosetta_parent(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            outside = root / "outside"
            outside.mkdir()
            (root / ".rosetta").mkdir()
            (root / ".rosetta/sessions").symlink_to(outside, target_is_directory=True)
            with self.assertRaises(ValueError):
                initialize(root)
            self.assertEqual(list(outside.iterdir()), [])

    def test_manifest_tracks_installed_hashes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            initialize(root)
            install_agents(root, "generic")
            state = json.loads((root / ".rosetta/agent-install.json").read_text(encoding="utf-8"))
            self.assertEqual(state["schema_version"], 1)
            self.assertEqual(state["version"], "1.0.0")
            self.assertIn(".agents/skills/rosetta/SKILL.md", state["files"])
            self.assertIn(".agents/skills/rosetta/references/judgment.md", state["files"])
            self.assertIn(".rosetta/.gitignore", state["files"])
            self.assertIn("AGENTS.md", state["blocks"])

    def test_install_local_cli_dry_run_reports_install_then_update(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".rosetta").mkdir()
            first = install_local_cli(root, dry_run=True)
            self.assertTrue(first["ok"])
            self.assertEqual(first["action"], "INSTALL")
            self.assertIn(".rosetta/.venv", first["path"])
            self.assertFalse((root / ".rosetta/.venv").exists())
            fake_bin = root / first["path"]
            fake_bin.parent.mkdir(parents=True, exist_ok=True)
            fake_bin.write_text("", encoding="utf-8")
            second = install_local_cli(root, dry_run=True)
            self.assertEqual(second["action"], "UPDATE")


if __name__ == "__main__":
    unittest.main()
