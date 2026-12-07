import json
import tempfile
import unittest
from pathlib import Path

from agent_rosetta.init_project import initialize
from agent_rosetta.tasks import create_task, get_task, list_tasks, next_task, update_task


class TaskTests(unittest.TestCase):
    def test_create_and_update_task_state(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            initialize(root)
            task = create_task(root, "api-login", "로그인 API")
            self.assertEqual(task["status"], "planned")
            updated = update_task(
                root, "api-login", status="blocked",
                priority="high", next_action="권한 정책 확인",
                blocked_reason="사용자 결정 필요",
            )
            self.assertEqual(updated["status"], "blocked")
            self.assertEqual(updated["blocked_reason"], "사용자 결정 필요")
            self.assertEqual(get_task(root, "api-login")["priority"], "high")

    def test_next_selects_highest_priority_active_task(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            initialize(root)
            create_task(root, "normal-task", "일반 작업")
            create_task(root, "urgent-task", "긴급 작업", priority="urgent")
            update_task(root, "normal-task", status="completed")
            self.assertEqual(next_task(root)["work_id"], "urgent-task")
            self.assertEqual([x["work_id"] for x in list_tasks(root)], ["urgent-task"])

    def test_next_skips_blocked_task_and_requires_blocker_reason(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            initialize(root)
            create_task(root, "blocked-task", "막힌 작업", priority="urgent")
            create_task(root, "ready-task", "진행 작업", priority="normal")
            with self.assertRaises(ValueError):
                update_task(root, "blocked-task", status="blocked")
            update_task(
                root, "blocked-task", status="blocked",
                blocked_reason="외부 승인 대기",
            )
            self.assertEqual(next_task(root)["work_id"], "ready-task")

    def test_legacy_work_item_gets_provisional_state(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / ".harness/03_work/legacy"
            folder.mkdir(parents=True)
            (folder / "design_spec.json").write_text(json.dumps({
                "approval": {"status": "approved"}
            }), encoding="utf-8")
            task = get_task(root, "legacy")
            self.assertEqual(task["status"], "ready")
            self.assertTrue(task["legacy"])


if __name__ == "__main__":
    unittest.main()
