import tempfile
import unittest
from pathlib import Path

from agent_rosetta.core import assemble_context, validate_impact
from agent_rosetta.init_project import initialize
from agent_rosetta.specs import approve_specs, build_graph, dependent_specs, impact_specs, write_graph


class SpecificationGraphTests(unittest.TestCase):
    def _spec(
        self,
        root: Path,
        folder: str,
        spec_id: str,
        spec_type: str,
        depends_on=None,
        *,
        status: str = "approved",
        references=None,
        implements=None,
        verifies=None,
        body: str | None = None,
    ):
        path = root / ".harness/specifications" / folder / f"{spec_id.split('.')[-1]}.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        def _fmt_list(name: str, items) -> str:
            if not items:
                return f"{name}: []\n"
            return f"{name}:\n" + "\n".join(f"  - {item}" for item in items) + "\n"
        content = body if body is not None else f"# {spec_id}\n"
        path.write_text(
            "---\n"
            f"id: {spec_id}\n"
            f"type: {spec_type}\n"
            f"status: {status}\n"
            "version: 1\n"
            + _fmt_list("depends_on", depends_on)
            + _fmt_list("references", references)
            + _fmt_list("implements", implements)
            + _fmt_list("verifies", verifies)
            + "---\n\n"
            + content,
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

    def test_references_allow_cycles_and_do_not_block_approval(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            initialize(root)
            self._spec(root, "behavior", "behavior.order.checkout", "behavior",
                       references=["behavior.payment.charge"])
            self._spec(root, "behavior", "behavior.payment.charge", "behavior",
                       status="proposed", references=["behavior.order.checkout"])
            _, errors, _ = build_graph(root)
            self.assertEqual(errors, [])
            work = root / ".harness/work/checkout-flow"
            work.mkdir(parents=True)
            (work / "impact_brief.json").write_text(
                '{"schema_version":"1.0","work_id":"checkout-flow",'
                '"spec_ids":["behavior.order.checkout"],"targets":[],"excluded":[]}',
                encoding="utf-8",
            )
            errors, _ = validate_impact(root, "checkout-flow")
            self.assertEqual(errors, [])

    def test_verifies_and_implements_reject_cycles(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            initialize(root)
            self._spec(root, "verification", "verification.a", "verification", verifies=["verification.b"])
            self._spec(root, "verification", "verification.b", "verification", verifies=["verification.a"])
            _, errors, _ = build_graph(root)
            self.assertTrue(any("verifies cycle detected" in error for error in errors))

    def test_impact_view_collects_all_relation_types(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            initialize(root)
            self._spec(root, "data", "data.order.schema", "data")
            self._spec(root, "behavior", "behavior.order.checkout", "behavior",
                       depends_on=["data.order.schema"])
            self._spec(root, "interface", "interface.order.api", "interface",
                       depends_on=["behavior.order.checkout"])
            self._spec(root, "behavior", "behavior.settlement.daily", "behavior",
                       references=["data.order.schema"])
            self._spec(root, "technical", "technical.order.store", "technical",
                       implements=["data.order.schema"])
            self._spec(root, "verification", "verification.order.e2e", "verification",
                       verifies=["data.order.schema"])
            impact = impact_specs(root, "data.order.schema")
            self.assertEqual(impact["depends_on"], ["behavior.order.checkout", "interface.order.api"])
            self.assertEqual(impact["references"], ["behavior.settlement.daily"])
            self.assertEqual(impact["implements"], ["technical.order.store"])
            self.assertEqual(impact["verifies"], ["verification.order.e2e"])

    def test_context_assembly_uses_topological_order_and_one_hop_references(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            initialize(root)
            self._spec(root, "requirements", "requirements.order.create", "requirements")
            self._spec(root, "behavior", "behavior.order.create", "behavior",
                       depends_on=["requirements.order.create"],
                       references=["quality.ux.flow"])
            self._spec(root, "quality", "quality.ux.flow", "quality",
                       status="proposed", references=["technical.theme.tokens"])
            self._spec(root, "technical", "technical.theme.tokens", "technical")
            work = root / ".harness/work/order-work"
            work.mkdir(parents=True)
            (work / "impact_brief.json").write_text(
                '{"schema_version":"1.0","work_id":"order-work",'
                '"spec_ids":["behavior.order.create"],"targets":[],"excluded":[]}',
                encoding="utf-8",
            )
            text, manifest, _ = assemble_context(root, "order-work")
            self.assertEqual(manifest["normative_specs"], ["requirements.order.create", "behavior.order.create"])
            self.assertEqual(manifest["referenced_specs"], ["quality.ux.flow"])
            req_pos = text.index("specifications/requirements/create.md")
            beh_pos = text.index("specifications/behavior/create.md")
            ref_pos = text.index("BEGIN REFERENCE .harness/specifications/quality/flow.md")
            self.assertLess(req_pos, beh_pos)
            self.assertLess(beh_pos, ref_pos)
            self.assertNotIn("specifications/technical/tokens.md", text)
            self.assertNotIn("technical.theme.tokens", manifest["referenced_specs"])

            text_no_ref, manifest_no_ref, _ = assemble_context(root, "order-work", include_references=False)
            self.assertEqual(manifest_no_ref["referenced_specs"], [])
            self.assertNotIn("BEGIN REFERENCE", text_no_ref)

    def test_context_assembly_max_depth_summarizes_deeper_prerequisites(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            initialize(root)
            self._spec(root, "requirements", "requirements.root", "requirements",
                       body="# Root Overview\n\nSECRET_ROOT_BODY_DETAIL\n")
            self._spec(root, "requirements", "requirements.mid", "requirements",
                       depends_on=["requirements.root"])
            self._spec(root, "behavior", "behavior.leaf", "behavior",
                       depends_on=["requirements.mid"])
            work = root / ".harness/work/depth-work"
            work.mkdir(parents=True)
            (work / "impact_brief.json").write_text(
                '{"schema_version":"1.0","work_id":"depth-work",'
                '"spec_ids":["behavior.leaf"],"targets":[],"excluded":[]}',
                encoding="utf-8",
            )
            text, manifest, _ = assemble_context(root, "depth-work", max_depth=1)
            self.assertEqual(manifest["normative_specs"], ["requirements.mid", "behavior.leaf"])
            self.assertEqual(manifest["summarized_specs"], ["requirements.root"])
            self.assertIn("BEGIN SUMMARY .harness/specifications/requirements/root.md", text)
            self.assertIn("title: Root Overview", text)
            self.assertNotIn("SECRET_ROOT_BODY_DETAIL", text)

    def test_impact_view_chains_verifies_and_reports_same_domain_unlinked(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            initialize(root)
            self._spec(root, "data", "data.reservation.table", "data")
            self._spec(root, "interface", "interface.reservation.api", "interface",
                       depends_on=["data.reservation.table"])
            self._spec(root, "verification", "verification.reservation.e2e", "verification",
                       verifies=["interface.reservation.api"])
            self._spec(root, "behavior", "behavior.reservation.create", "behavior")
            self._spec(root, "behavior", "behavior.auth.login", "behavior")
            impact = impact_specs(root, "data.reservation.table")
            self.assertEqual(impact["depends_on"], ["interface.reservation.api"])
            self.assertEqual(impact["verifies"], ["verification.reservation.e2e"])
            self.assertEqual(impact["same_domain_unlinked"], ["behavior.reservation.create"])

    def test_approve_specs_by_work_id_and_dry_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            initialize(root)
            req_path = self._spec(root, "requirements", "requirements.order.create", "requirements",
                                  status="proposed", body="# Order Req\n\nKeep body intact.\n")
            beh_path = self._spec(root, "behavior", "behavior.order.create", "behavior",
                                  depends_on=["requirements.order.create"], status="proposed")
            work = root / ".harness/work/order-work"
            work.mkdir(parents=True)
            (work / "impact_brief.json").write_text(
                '{"schema_version":"1.0","work_id":"order-work",'
                '"spec_ids":["behavior.order.create"],"targets":[],"excluded":[]}',
                encoding="utf-8",
            )
            preview = approve_specs(root, work_id="order-work", dry_run=True)
            self.assertEqual(preview["approved"], ["requirements.order.create", "behavior.order.create"])
            self.assertIn("status: proposed", req_path.read_text(encoding="utf-8"))

            result = approve_specs(root, work_id="order-work")
            self.assertEqual(result["approved"], ["requirements.order.create", "behavior.order.create"])
            self.assertIn("status: approved", req_path.read_text(encoding="utf-8"))
            self.assertIn("Keep body intact.", req_path.read_text(encoding="utf-8"))
            self.assertIn("status: approved", beh_path.read_text(encoding="utf-8"))
            self.assertTrue((root / ".harness/graph/graph.json").is_file())
            ledger = (work / "ledger.jsonl").read_text(encoding="utf-8")
            self.assertIn("spec_approved", ledger)
            errors, _ = validate_impact(root, "order-work")
            self.assertEqual(errors, [])


if __name__ == "__main__":
    unittest.main()
