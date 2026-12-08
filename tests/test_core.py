import re
import tempfile
import unittest
from pathlib import Path

from agent_rosetta import __version__
from agent_rosetta.heat import bump_heat, decay_heat, hot_symbols, load_heat
from agent_rosetta.init_project import initialize
from agent_rosetta.precedents import add_precedent, list_precedents, normalize_fallacy


class CoreAndMemoryTests(unittest.TestCase):
    def test_init_creates_empty_precedents_and_heat_without_legacy_harness(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            initialize(root)
            prec = root / ".rosetta/precedents.md"
            self.assertTrue(prec.is_file())
            self.assertEqual(prec.read_text(encoding="utf-8"), "")
            self.assertTrue((root / ".rosetta/heat.json").is_file())
            self.assertTrue((root / ".rosetta/sessions").is_dir())
            self.assertFalse((root / ".harness").exists())

    def test_init_preserves_existing_precedents_and_heat(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            initialize(root)
            add_precedent(
                root,
                fallacies=["7"],
                incident="재고 복구 누락",
                principle="주문 취소는 항상 환불 후 재고 복구를 호출한다.",
            )
            before = (root / ".rosetta/precedents.md").read_text(encoding="utf-8")
            initialize(root)
            self.assertEqual((root / ".rosetta/precedents.md").read_text(encoding="utf-8"), before)

    def test_package_version_matches_pyproject(self):
        pyproject = Path(__file__).resolve().parents[1] / "pyproject.toml"
        match = re.search(r'(?m)^version\s*=\s*"([^"]+)"$', pyproject.read_text(encoding="utf-8"))
        self.assertIsNotNone(match)
        self.assertEqual(__version__, match.group(1))
        self.assertEqual(__version__, "1.0.0")

    def test_precedents_add_list_and_fallacy_normalization(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            initialize(root)
            self.assertEqual(list_precedents(root), [])
            self.assertEqual(normalize_fallacy("2"), "애매어의 오류")
            self.assertEqual(normalize_fallacy("non_sequitur"), "비약의 오류")
            with self.assertRaises(ValueError):
                normalize_fallacy("unknown-fallacy")

            first = add_precedent(
                root,
                fallacies=["애매어의 오류", "7"],
                incident="주문 취소 시 환불과 재고 복구를 누락함.",
                principle="주문 취소는 cancel -> refund -> release 단일 사슬이다.",
                golden_test="tests/golden/test_precedent_001_cancel.py",
                date_str="2026-12-08",
            )
            second = add_precedent(
                root,
                fallacies=["1"],
                incident="Mock으로 구현만 복제해 테스트함.",
                principle="결제 연동 통합 테스트는 실제 서비스 경계를 호출한다.",
                date_str="2026-12-08",
            )
            self.assertEqual(first["number"], 1)
            self.assertEqual(second["number"], 2)
            entries = list_precedents(root)
            self.assertEqual(len(entries), 2)
            self.assertEqual(entries[0]["fallacies"], ["애매어의 오류", "비약의 오류"])
            self.assertEqual(entries[0]["golden_test"], "tests/golden/test_precedent_001_cancel.py")
            self.assertEqual(entries[1]["fallacies"], ["선결문제 요구"])

    def test_heat_bump_decay_and_threshold_alerts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            initialize(root)
            bump_heat(root, "order.service.cancel_order", "segfault")
            self.assertEqual(hot_symbols(root), {})
            bump_heat(root, "order.service.cancel_order", "indictment")
            alerts = hot_symbols(root, ["order.service.cancel_order"])
            self.assertEqual(alerts, {"order.service.cancel_order": 3.0})
            decayed = decay_heat(root, ["order.service.cancel_order"])
            self.assertLess(decayed["order.service.cancel_order"], 3.0)
            self.assertEqual(hot_symbols(root), {})
            data = load_heat(root)
            self.assertEqual(data["symbols"]["order.service.cancel_order"]["passes"], 1)


if __name__ == "__main__":
    unittest.main()
