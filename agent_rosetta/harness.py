"""Execute one task and decide completion from evidence."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from enum import Enum
from hashlib import sha256
from uuid import uuid4


class Status(str, Enum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    VERIFYING = "VERIFYING"
    DONE = "DONE"
    FAILED = "FAILED"


class Verdict(str, Enum):
    PASS = "PASS"
    FAIL = "FAIL"
    NOT_RUN = "NOT_RUN"


@dataclass(frozen=True)
class TaskSpec:
    task_id: str
    version: str
    scope: str
    acceptance_ids: tuple[str, ...]
    contract_ref: str | None = None


@dataclass(frozen=True)
class VerificationPlan:
    version: str
    requirements: tuple[tuple[str, tuple[str, ...]], ...]

    def required_checks(self, task: TaskSpec) -> tuple[str, ...]:
        requirements = dict(self.requirements)
        if (
            not task.acceptance_ids
            or len(set(task.acceptance_ids)) != len(task.acceptance_ids)
            or len(requirements) != len(self.requirements)
            or requirements.keys() != set(task.acceptance_ids)
            or any(not checks or not all(checks) for checks in requirements.values())
        ):
            raise ValueError("Each acceptance condition must have required checks.")
        return tuple(dict.fromkeys(check for checks in requirements.values() for check in checks))


@dataclass(frozen=True)
class CheckResult:
    attempt_id: str
    snapshot_id: str
    plan_version: str
    check_id: str
    verdict: Verdict
    log_ref: str | None = None


@dataclass
class Attempt:
    task_id: str
    spec_version: str
    plan_version: str
    attempt_id: str = field(default_factory=lambda: str(uuid4()))
    snapshot_id: str | None = None
    status: Status = Status.PENDING
    history: list[Status] = field(default_factory=lambda: [Status.PENDING])
    results: list[CheckResult] = field(default_factory=list)
    failure_reason: str | None = None

    def _transition(self, status: Status) -> None:
        self.status = status
        self.history.append(status)


def completion_error(
    attempt: Attempt, required_checks: tuple[str, ...]
) -> str | None:
    """Return the reason the supplied evidence cannot complete this attempt."""
    if not attempt.snapshot_id or not required_checks:
        return "A snapshot and required checks are needed."
    results = {result.check_id: result for result in attempt.results}
    if len(results) != len(attempt.results):
        return "Duplicate check results."
    if results.keys() != set(required_checks):
        return "Check results do not match the required checks."
    for result in results.values():
        if (
            result.attempt_id != attempt.attempt_id
            or result.snapshot_id != attempt.snapshot_id
            or result.plan_version != attempt.plan_version
        ):
            return f"{result.check_id}: evidence identifiers do not match."
        if result.verdict is not Verdict.PASS:
            return f"{result.check_id}: {result.verdict.value}."
    return None


Implement = Callable[[TaskSpec], bytes]
Check = Callable[[bytes], tuple[Verdict, str | None]]


def run(
    task: TaskSpec,
    plan: VerificationPlan,
    implement: Implement,
    checks: Mapping[str, Check],
) -> Attempt:
    attempt = Attempt(task.task_id, task.version, plan.version)
    try:
        required_checks = plan.required_checks(task)
        missing_checks = [check_id for check_id in required_checks if check_id not in checks]
        if missing_checks:
            raise ValueError(f"Unregistered checks: {', '.join(missing_checks)}")
        selected_checks = {check_id: checks[check_id] for check_id in required_checks}
    except ValueError as error:
        attempt.failure_reason = f"Route: {error}"
        attempt._transition(Status.FAILED)
        return attempt

    attempt._transition(Status.RUNNING)
    try:
        snapshot = implement(task)
        if not isinstance(snapshot, bytes):
            raise TypeError("Implementation must return snapshot bytes.")
        attempt.snapshot_id = sha256(snapshot).hexdigest()
    except Exception as error:
        attempt.failure_reason = f"Implement: {error}"
        attempt._transition(Status.FAILED)
        return attempt

    attempt._transition(Status.VERIFYING)
    check_errors = []
    for check_id, check in selected_checks.items():
        try:
            verdict, log_ref = check(snapshot)
            if not isinstance(verdict, Verdict):
                raise TypeError("Check must return a Verdict.")
        except Exception as error:
            verdict, log_ref = Verdict.NOT_RUN, None
            check_errors.append(f"{check_id}: {error}")
        attempt.results.append(
            CheckResult(attempt.attempt_id, attempt.snapshot_id, plan.version, check_id, verdict, log_ref)
        )

    attempt.failure_reason = completion_error(attempt, required_checks)
    if check_errors:
        attempt.failure_reason = "Verify: " + " | ".join(check_errors)
    attempt._transition(Status.FAILED if attempt.failure_reason else Status.DONE)
    return attempt
