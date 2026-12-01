"""Run a local example of the harness."""

import argparse
import json
from dataclasses import asdict

from .harness import Status, TaskSpec, Verdict, VerificationPlan, run


def demo_check(snapshot: bytes) -> tuple[Verdict, str | None]:
    verdict = Verdict.PASS if snapshot.strip() == b"hello rosetta" else Verdict.FAIL
    return verdict, None


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the agent-rosetta example.")
    parser.add_argument("--fail", action="store_true", help="Submit a failing example.")
    args = parser.parse_args()
    task = TaskSpec("demo", "1", "Submit a greeting", ("AC-01",))
    plan = VerificationPlan("1", (("AC-01", ("greeting",)),))

    def implement(_task: TaskSpec) -> bytes:
        return b"wrong greeting" if args.fail else b"hello rosetta\n"

    attempt = run(task, plan, implement, {"greeting": demo_check})
    print(json.dumps(asdict(attempt), indent=2))
    return 0 if attempt.status is Status.DONE else 1


if __name__ == "__main__":
    raise SystemExit(main())
