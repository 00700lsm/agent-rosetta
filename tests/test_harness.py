from dataclasses import replace
from unittest import TestCase

from agent_rosetta.harness import (
    Status,
    TaskSpec,
    Verdict,
    VerificationPlan,
    completion_error,
    run,
)


class HarnessTest(TestCase):
    task = TaskSpec("task", "1", "scope", ("AC-01",))
    plan = VerificationPlan("1", (("AC-01", ("contract", "integration")),))

    def execute(self, snapshot=b"sample", verdict=Verdict.PASS):
        def contract(content):
            self.assertEqual(content, snapshot)
            return Verdict.PASS, None

        return run(
            self.task,
            self.plan,
            lambda task: snapshot,
            {"contract": contract, "integration": lambda content: (verdict, None)},
        )

    def test_records_completed_attempt(self):
        attempt = self.execute()
        self.assertEqual(
            attempt.history,
            [Status.PENDING, Status.RUNNING, Status.VERIFYING, Status.DONE],
        )
        self.assertIsNone(attempt.failure_reason)

    def test_rejects_failed_and_unexecuted_checks(self):
        for verdict in (Verdict.FAIL, Verdict.NOT_RUN):
            with self.subTest(verdict=verdict):
                attempt = self.execute(verdict=verdict)
                self.assertEqual(attempt.status, Status.FAILED)
                self.assertIn(verdict.value, attempt.failure_reason)

    def test_rejects_missing_and_mismatched_evidence(self):
        required = self.plan.required_checks(self.task)
        attempt = self.execute()
        original_results = attempt.results.copy()
        result = attempt.results.pop()
        self.assertIsNotNone(completion_error(attempt, required))
        for field in ("snapshot_id", "attempt_id", "plan_version"):
            with self.subTest(field=field):
                attempt.results[:] = [original_results[0], replace(result, **{field: "different"})]
                self.assertIn("identifiers", completion_error(attempt, required))

    def test_retry_has_new_identity_and_new_snapshot(self):
        first = self.execute(verdict=Verdict.FAIL)
        second = self.execute(snapshot=b"fixed")
        self.assertNotEqual(first.attempt_id, second.attempt_id)
        self.assertNotEqual(first.snapshot_id, second.snapshot_id)
        self.assertEqual(second.status, Status.DONE)

    def test_route_rejects_uncovered_conditions(self):
        plan = VerificationPlan("1", (("AC-01", ()),))
        attempt = run(self.task, plan, lambda task: self.fail("ran implement"), {})
        self.assertEqual(attempt.history, [Status.PENDING, Status.FAILED])
        self.assertIn("Route", attempt.failure_reason)
