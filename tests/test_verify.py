import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from agent_rosetta.harness import Status, Verdict
from agent_rosetta.verify import verify


class VerifyTest(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.git("init", "-q")
        (self.root / ".rosetta").mkdir()
        (self.root / "sample.txt").write_text("committed", encoding="utf-8")

    def git(self, *args):
        result = subprocess.run(
            ["git", *args], cwd=self.root, capture_output=True, check=True, text=True
        )
        return result.stdout.strip()

    def commit_plan(self, checks):
        plan = {
            "task_id": "test",
            "version": "1",
            "scope": "Verify the selected commit",
            "requirements": {"AC-01": ["test"]},
            "checks": checks,
        }
        (self.root / ".rosetta/verify.json").write_text(json.dumps(plan), encoding="utf-8")
        self.git("add", ".")
        self.git("-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                 "commit", "-qm", "Set up test")
        return self.git("rev-parse", "HEAD")

    def test_uses_committed_snapshot_and_saves_evidence(self):
        argv = [sys.executable, "-c",
                "from pathlib import Path; assert Path('sample.txt').read_text() == 'committed'"]
        commit = self.commit_plan({"test": argv})
        (self.root / "sample.txt").write_text("working copy", encoding="utf-8")
        attempt, record_path = verify(self.root, "HEAD", ".rosetta/verify.json", 10)
        record = json.loads(record_path.read_text(encoding="utf-8"))
        self.assertIs(attempt.status, Status.DONE)
        self.assertEqual(record["commit"], commit)
        self.assertEqual(record["checks"]["test"], argv)
        self.assertEqual(record["results"][0]["plan_version"], record["plan_version"])
        self.assertIn("Exit code: 0", record_path.with_name("check-1.log").read_text())
        self.assertEqual((self.root / "sample.txt").read_text(), "working copy")
        self.assertEqual(self.git("worktree", "list", "--porcelain").count("worktree "), 1)

    def test_fails_for_a_check_that_changes_the_snapshot(self):
        argv = [sys.executable, "-c",
                "from pathlib import Path; Path('sample.txt').write_text('changed')"]
        self.commit_plan({"test": argv})
        attempt, record_path = verify(self.root, "HEAD", ".rosetta/verify.json", 10)
        self.assertIs(attempt.status, Status.FAILED)
        self.assertIs(attempt.results[0].verdict, Verdict.FAIL)
        self.assertIn("changed the verified checkout", record_path.with_name("check-1.log").read_text())

    def test_cannot_complete_with_missing_and_unrunnable_checks(self):
        self.commit_plan({})
        unregistered, _ = verify(self.root, "HEAD", ".rosetta/verify.json", 10)
        self.assertIs(unregistered.status, Status.FAILED)
        self.assertIn("Unregistered checks", unregistered.failure_reason)
        self.commit_plan({"test": ["/missing-rosetta-test-executable"]})
        unrunnable, _ = verify(self.root, "HEAD", ".rosetta/verify.json", 10)
        self.assertIs(unrunnable.status, Status.FAILED)
        self.assertIs(unrunnable.results[0].verdict, Verdict.NOT_RUN)
        self.assertNotEqual(unregistered.attempt_id, unrunnable.attempt_id)
