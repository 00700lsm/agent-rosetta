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
            (root / ".harness").mkdir()
            result = install_agents(root, "claude,cursor,codex")
            self.assertEqual(result["conflicts"], 0)
            self.assertTrue((root / "AGENTS.md").is_file())
            self.assertTrue((root / ".agents/skills/rosetta/SKILL.md").is_file())
            self.assertTrue((root / ".agents/skills/rosetta/references/start.md").is_file())
            self.assertTrue((root / ".agents/skills/rosetta/references/revise.md").is_file())
            self.assertTrue((root / ".agents/skills/rosetta/references/verify.md").is_file())
            skill = (root / ".agents/skills/rosetta/SKILL.md").read_text(encoding="utf-8")
            self.assertIn("/rosetta start", skill)
            self.assertIn("/rosetta revise", skill)
            self.assertIn(".harness/.venv/bin/rosetta", skill)
            self.assertIn("BDD", skill)
            harness_gitignore = (root / ".harness/.gitignore").read_text(encoding="utf-8")
            self.assertIn(".venv/", harness_gitignore)
            self.assertNotIn("rosetta design validate --work-id", skill)
            revise_ref = (root / ".agents/skills/rosetta/references/revise.md").read_text(encoding="utf-8")
            self.assertIn("rosetta spec impact", revise_ref)
            self.assertIn("rosetta spec approve", revise_ref)
            self.assertIn("## History", revise_ref)
            start_ref = (root / ".agents/skills/rosetta/references/start.md").read_text(encoding="utf-8")
            self.assertIn("Project-wide baseline check", start_ref)
            self.assertIn("requirements.project.prd", start_ref)
            self.assertIn("data.project.schema", start_ref)
            self.assertIn("technical.project.stack", start_ref)
            self.assertIn("Flyway", start_ref)
            self.assertIn("## History", start_ref)
            self.assertIn("Purpose & target users", start_ref)
            self.assertIn("State-action matrix", start_ref)
            self.assertIn("Anti-patterns to avoid", start_ref)
            behavior_readme = (root / ".harness/specifications/behavior/README.md").read_text(encoding="utf-8")
            self.assertIn("Purpose & target users", behavior_readme)
            self.assertIn("Workflow & role handoffs", behavior_readme)
            self.assertIn("State-action matrix", behavior_readme)
            verify_ref = (root / ".agents/skills/rosetta/references/verify.md").read_text(encoding="utf-8")
            self.assertIn("Adversarial / Abuse-case BDD", verify_ref)
            self.assertIn("Authorization & IDOR", verify_ref)
            verification_readme = (root / ".harness/specifications/verification/README.md").read_text(encoding="utf-8")
            self.assertIn("Adversarial / Abuse-case BDD", verification_readme)
            self.assertTrue((root / ".claude/skills/rosetta/SKILL.md").is_file())
            self.assertTrue((root / ".claude/skills/rosetta/references/start.md").is_file())
            self.assertTrue((root / ".cursor/rules/rosetta.mdc").is_file())
            self.assertTrue((root / ".cursor/skills/rosetta/references/verify.md").is_file())
            self.assertTrue((root / ".harness/governance/principles.md").is_file())
            self.assertFalse((root / "GEMINI.md").exists())

    def test_existing_instruction_file_is_preserved_and_managed_block_appended(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".harness").mkdir()
            original = "# My project\n\nDo not change this.\n"
            (root / "AGENTS.md").write_text(original, encoding="utf-8")
            install_agents(root, "generic")
            updated = (root / "AGENTS.md").read_text(encoding="utf-8")
            self.assertTrue(updated.startswith(original))
            self.assertIn("agent-rosetta", updated)

    def test_update_preserves_user_edited_managed_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".harness").mkdir()
            install_agents(root, "generic")
            path = root / ".agents/skills/rosetta/SKILL.md"
            path.write_text(path.read_text(encoding="utf-8") + "\n# local edit\n", encoding="utf-8")
            result = update_agents(root)
            self.assertEqual(result["conflicts"], 1)
            self.assertIn("# local edit", path.read_text(encoding="utf-8"))

    def test_dry_run_does_not_write_files_or_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".harness").mkdir()
            result = install_agents(root, "generic", dry_run=True)
            self.assertGreater(result["installed"], 0)
            self.assertFalse((root / "AGENTS.md").exists())
            self.assertFalse((root / ".harness/agent-install.json").exists())

    def test_removed_managed_file_is_not_recreated(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".harness").mkdir()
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
            (root / ".harness").mkdir()
            install_agents(root, "generic")
            path = root / "AGENTS.md"
            path.write_text("# project instructions\n", encoding="utf-8")
            result = update_agents(root)
            self.assertTrue(any(
                item["path"] == "AGENTS.md" and item["action"] == "ABSENT"
                for item in result["actions"]
            ))
            self.assertEqual(path.read_text(encoding="utf-8"), "# project instructions\n")

    def test_init_rejects_symlinked_harness_parent(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            outside = root / "outside"
            outside.mkdir()
            (root / ".harness").mkdir()
            (root / ".harness/specifications").symlink_to(outside, target_is_directory=True)
            with self.assertRaises(ValueError):
                initialize(root)
            self.assertEqual(list(outside.iterdir()), [])

    def test_manifest_tracks_installed_hashes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".harness").mkdir()
            install_agents(root, "generic")
            state = json.loads((root / ".harness/agent-install.json").read_text(encoding="utf-8"))
            self.assertEqual(state["schema_version"], 1)
            self.assertIn(".agents/skills/rosetta/SKILL.md", state["files"])
            self.assertIn(".agents/skills/rosetta/references/start.md", state["files"])
            self.assertIn(".harness/governance/principles.md", state["files"])
            self.assertIn("AGENTS.md", state["blocks"])

    def test_install_local_cli_dry_run_reports_install_then_update(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".harness").mkdir()
            first = install_local_cli(root, dry_run=True)
            self.assertTrue(first["ok"])
            self.assertEqual(first["action"], "INSTALL")
            self.assertFalse((root / ".harness/.venv").exists())
            fake_bin = root / first["path"]
            fake_bin.parent.mkdir(parents=True, exist_ok=True)
            fake_bin.write_text("", encoding="utf-8")
            second = install_local_cli(root, dry_run=True)
            self.assertEqual(second["action"], "UPDATE")


if __name__ == "__main__":
    unittest.main()
