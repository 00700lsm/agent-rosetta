import subprocess
import tempfile
import unittest
from pathlib import Path

from agent_rosetta.heat import load_heat
from agent_rosetta.init_project import initialize
from agent_rosetta.mprotect import check_lock, lock_session
from agent_rosetta.verdict import parse_verdict_text


def _git(root: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-C", str(root), *args],
        check=True,
        capture_output=True,
        text=True,
    )


def _init_git_repo(root: Path) -> None:
    _git(root, "init")
    _git(root, "config", "user.email", "test@example.com")
    _git(root, "config", "user.name", "Tester")
    _git(root, "config", "commit.gpgsign", "false")


class VerdictAndMprotectTests(unittest.TestCase):
    def test_verdict_parses_pipe_syntax_and_standard_yaml(self):
        pipe_yaml = """
task: "주문 취소 시 결제 환불 및 재고 복구 연동"
premises:
  - "결제 완료(PAID) 상태의 주문만 취소 가능하다."
  - "환불 API 실패 시 주문 상태는 유지하고 재고는 복구하지 않는다."
causal_chain:
  - step: "When 취소 요청"   | symbol: "order.service.cancel_order"   | perm: "W"
  - step: "And 결제 환불"    | symbol: "payment.service.refund"       | perm: "R (call required)"
  - step: "Then 재고 복구"   | symbol: "inventory.service.release"    | perm: "R (call required)"
keep_invariants:
  - "일반 주문 생성(create_order) 로직 변경 금지"
"""
        verdict = parse_verdict_text(pipe_yaml)
        self.assertEqual(verdict.writable_symbols, ["order.service.cancel_order"])
        self.assertEqual(verdict.readable_symbols, ["payment.service.refund", "inventory.service.release"])
        self.assertEqual(verdict.required_calls, ["payment.service.refund", "inventory.service.release"])

    def test_verdict_rejects_missing_premises_or_invalid_perm(self):
        with self.assertRaises(ValueError):
            parse_verdict_text("task: x\npremises: []\ncausal_chain:\n  - step: a\n    symbol: b\n    perm: W\n")
        with self.assertRaises(ValueError):
            parse_verdict_text("task: x\npremises:\n  - ok\ncausal_chain:\n  - step: a\n    symbol: b\n    perm: X\n")

    def test_mprotect_allows_writable_symbol_and_blocks_prot_read_segfault(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _init_git_repo(root)
            initialize(root)

            service = root / "order" / "service.py"
            service.parent.mkdir(parents=True)
            service.write_text(
                "def create_order(amount: int) -> dict:\n"
                "    return {'status': 'PAID', 'amount': amount}\n\n"
                "def cancel_order(order: dict) -> dict:\n"
                "    order['status'] = 'CANCELLED'\n"
                "    return order\n",
                encoding="utf-8",
            )
            _git(root, "add", ".")
            _git(root, "commit", "-m", "initial")

            verdict_path = root / ".rosetta/sessions/cancel-flow/verdict.yaml"
            verdict_path.parent.mkdir(parents=True, exist_ok=True)
            verdict_path.write_text(
                'task: "주문 취소 연동"\n'
                "premises:\n"
                '  - "PAID 상태만 취소 가능"\n'
                "causal_chain:\n"
                '  - step: "When 취소 요청" | symbol: "order.service.cancel_order" | perm: "W"\n',
                encoding="utf-8",
            )
            lock_out = lock_session(root, verdict_path)
            self.assertEqual(lock_out["lock"]["session_id"], "cancel-flow")

            # Editing cancel_order + adding an import in the same file -> MPROTECT OK
            service.write_text(
                "import logging\n\n"
                "def create_order(amount: int) -> dict:\n"
                "    return {'status': 'PAID', 'amount': amount}\n\n"
                "def cancel_order(order: dict) -> dict:\n"
                "    if order['status'] != 'PAID':\n"
                "        raise ValueError('only PAID')\n"
                "    order['status'] = 'CANCELLED'\n"
                "    return order\n",
                encoding="utf-8",
            )
            ok_result = check_lock(root)
            self.assertTrue(ok_result["ok"], ok_result["violations"])

            # Now touch PROT_READ symbol `create_order` -> SEGFAULT + heat bump
            service.write_text(
                "import logging\n\n"
                "def create_order(amount: int) -> dict:\n"
                "    return {'status': 'PAID', 'amount': amount * 2}\n\n"
                "def cancel_order(order: dict) -> dict:\n"
                "    order['status'] = 'CANCELLED'\n"
                "    return order\n",
                encoding="utf-8",
            )
            bad_result = check_lock(root)
            self.assertFalse(bad_result["ok"])
            self.assertTrue(any(v["symbol"] == "order.service.create_order" for v in bad_result["violations"]))
            heat = load_heat(root)
            self.assertGreater(heat["symbols"]["order.service.create_order"]["heat"], 0.0)


if __name__ == "__main__":
    unittest.main()
