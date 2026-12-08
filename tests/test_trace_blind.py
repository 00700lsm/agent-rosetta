import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from agent_rosetta.init_project import initialize
from agent_rosetta.mprotect import lock_session
from agent_rosetta.tracer import build_blind_bundle, run_trace


def _git(root: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-C", str(root), *args],
        check=True,
        capture_output=True,
        text=True,
    )


def _setup_mini_commerce(root: Path) -> None:
    _git(root, "init")
    _git(root, "config", "user.email", "test@example.com")
    _git(root, "config", "user.name", "Tester")
    _git(root, "config", "commit.gpgsign", "false")
    initialize(root)

    for pkg in ("order", "payment", "inventory"):
        (root / pkg).mkdir(parents=True, exist_ok=True)
        (root / pkg / "__init__.py").write_text("", encoding="utf-8")

    (root / "payment/service.py").write_text(
        "def refund(order_id: str) -> bool:\n    return True\n",
        encoding="utf-8",
    )
    (root / "inventory/service.py").write_text(
        "def release(order_id: str) -> bool:\n    return True\n",
        encoding="utf-8",
    )
    (root / "order/service.py").write_text(
        "def cancel_order(order_id: str) -> str:\n    return 'CANCELLED'\n",
        encoding="utf-8",
    )
    _git(root, "add", ".")
    _git(root, "commit", "-m", "initial mini app")


class TraceAndBlindBundleTests(unittest.TestCase):
    def test_trace_captures_call_sequence_and_blind_bundle_hides_verdict(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _setup_mini_commerce(root)

            verdict_path = root / ".rosetta/sessions/s1/verdict.yaml"
            verdict_path.parent.mkdir(parents=True, exist_ok=True)
            verdict_path.write_text(
                'task: "SECRET_PROMPT_MARKER_TASK"\n'
                "premises:\n"
                '  - "SECRET_PREMISE_MARKER_PAID_ONLY"\n'
                "causal_chain:\n"
                '  - step: "When cancel" | symbol: "order.service.cancel_order" | perm: "W"\n'
                '  - step: "And refund"  | symbol: "payment.service.refund"     | perm: "R (call required)"\n'
                '  - step: "Then release"| symbol: "inventory.service.release"  | perm: "R (call required)"\n'
                "keep_invariants:\n"
                '  - "SECRET_INVARIANT_MARKER"\n',
                encoding="utf-8",
            )
            lock_session(root, verdict_path, session_id="s1")

            # Implement full causal chain
            (root / "order/service.py").write_text(
                "from inventory.service import release\n"
                "from payment.service import refund\n\n"
                "def cancel_order(order_id: str) -> str:\n"
                "    if refund(order_id):\n"
                "        release(order_id)\n"
                "        return 'CANCELLED'\n"
                "    return 'PAID'\n",
                encoding="utf-8",
            )
            tests_dir = root / "tests"
            tests_dir.mkdir()
            (tests_dir / "test_cancel.py").write_text(
                "from order.service import cancel_order\n\n"
                "def test_cancel_order_calls_refund_and_release():\n"
                "    assert cancel_order('ORD-1') == 'CANCELLED'\n",
                encoding="utf-8",
            )

            evidence = run_trace(root, "tests/test_cancel.py", session_id="s1", python_executable=sys.executable)
            self.assertEqual(evidence["pytest_exit_code"], 0)
            self.assertEqual(evidence["missing_required_calls"], [])
            edges = evidence["dynamic_traces"][0]["edges"]
            self.assertIn("order.service.cancel_order -> payment.service.refund", edges)
            self.assertIn("order.service.cancel_order -> inventory.service.release", edges)

            bundle = build_blind_bundle(root, session_id="s1")
            self.assertIn("order.service.cancel_order -> payment.service.refund", bundle)
            self.assertIn("release(order_id)", bundle)
            # Blind isolation guarantee: zero verdict/premise/prompt leakage
            self.assertNotIn("SECRET_PROMPT_MARKER_TASK", bundle)
            self.assertNotIn("SECRET_PREMISE_MARKER_PAID_ONLY", bundle)
            self.assertNotIn("SECRET_INVARIANT_MARKER", bundle)

    def test_trace_flags_missing_required_causal_call(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _setup_mini_commerce(root)

            verdict_path = root / ".rosetta/sessions/s2/verdict.yaml"
            verdict_path.parent.mkdir(parents=True, exist_ok=True)
            verdict_path.write_text(
                'task: "cancel"\n'
                "premises:\n"
                '  - "must release stock"\n'
                "causal_chain:\n"
                '  - step: "When cancel" | symbol: "order.service.cancel_order" | perm: "W"\n'
                '  - step: "Then release"| symbol: "inventory.service.release"  | perm: "R (call required)"\n',
                encoding="utf-8",
            )
            lock_session(root, verdict_path, session_id="s2")

            tests_dir = root / "tests"
            tests_dir.mkdir()
            (tests_dir / "test_cancel.py").write_text(
                "from order.service import cancel_order\n\n"
                "def test_cancel_missing_release():\n"
                "    assert cancel_order('ORD-1') == 'CANCELLED'\n",
                encoding="utf-8",
            )
            evidence = run_trace(root, "tests/test_cancel.py", session_id="s2", python_executable=sys.executable)
            self.assertEqual(evidence["pytest_exit_code"], 0)
            self.assertEqual(evidence["missing_required_calls"], ["inventory.service.release"])


if __name__ == "__main__":
    unittest.main()
