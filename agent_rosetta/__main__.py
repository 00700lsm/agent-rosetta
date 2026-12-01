"""Run the agent-rosetta verification CLI."""

import argparse
import json
import math
import subprocess
import sys
from dataclasses import asdict
from pathlib import Path

from .harness import Status, TaskSpec, Verdict, VerificationPlan, run
from .verify import verify


def demo_check(snapshot: bytes) -> tuple[Verdict, str | None]:
    verdict = Verdict.PASS if snapshot.strip() == b"hello rosetta" else Verdict.FAIL
    return verdict, None


def demo(fail: bool) -> int:
    task = TaskSpec("demo", "1", "Submit a greeting", ("AC-01",))
    plan = VerificationPlan("1", (("AC-01", ("greeting",)),))

    def implement(_task: TaskSpec) -> bytes:
        return b"wrong greeting" if fail else b"hello rosetta\n"

    attempt = run(task, plan, implement, {"greeting": demo_check})
    print(json.dumps(asdict(attempt), indent=2))
    return 0 if attempt.status is Status.DONE else 1


def main() -> int:
    parser = argparse.ArgumentParser(prog="rosetta")
    parser.add_argument("--fail", action="store_true", help="Run a failing built-in example.")
    commands = parser.add_subparsers(dest="command")
    verifier = commands.add_parser("verify", help="Verify a Git commit and save the evidence.")
    verifier.add_argument("--ref", default="HEAD", help="Commit or ref to verify.")
    verifier.add_argument("--plan", default=".rosetta/verify.json", help="Plan path in that commit.")
    verifier.add_argument("--timeout", type=float, default=300, help="Seconds per check (default: 300).")
    args = parser.parse_args()
    if args.command is None:
        return demo(args.fail)
    if args.fail:
        parser.error("--fail is for the built-in example.")
    if not math.isfinite(args.timeout) or args.timeout <= 0:
        parser.error("--timeout must be a positive, finite number.")

    try:
        attempt, record = verify(Path.cwd(), args.ref, args.plan, args.timeout)
    except subprocess.CalledProcessError as error:
        print(f"rosetta: {error.stderr.strip()}", file=sys.stderr)
        return 2
    except (OSError, ValueError) as error:
        print(f"rosetta: {error}", file=sys.stderr)
        return 2

    print(f"{attempt.status.value} {record}")
    if attempt.failure_reason:
        print(attempt.failure_reason, file=sys.stderr)
    return 0 if attempt.status is Status.DONE else 1


if __name__ == "__main__":
    raise SystemExit(main())
