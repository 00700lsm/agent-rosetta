"""Run a project's required checks in a detached Git worktree."""

import json
import subprocess
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from .harness import Attempt, TaskSpec, Verdict, VerificationPlan, run


def git(directory: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", *args], cwd=directory, capture_output=True, check=True, text=True
    )
    return result.stdout.strip()


def load_plan(
    checkout: Path, plan_path: str
) -> tuple[TaskSpec, VerificationPlan, dict[str, tuple[str, ...]]]:
    path = (checkout / plan_path).resolve()
    if not path.is_relative_to(checkout):
        raise ValueError("The plan must be inside the verified worktree.")
    raw = path.read_bytes()
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError("The plan must be a JSON object.")
    for key in ("task_id", "version", "scope"):
        if not isinstance(data.get(key), str) or not data[key].strip():
            raise ValueError(f"{key} must be a nonempty string.")

    requirements = data.get("requirements")
    checks = data.get("checks")
    if not isinstance(requirements, dict) or not isinstance(checks, dict):
        raise ValueError("requirements and checks must be objects.")

    def strings(values: object) -> bool:
        return (
            isinstance(values, list)
            and bool(values)
            and all(isinstance(value, str) and value.strip() for value in values)
        )

    if not all(key.strip() and strings(ids) for key, ids in requirements.items()):
        raise ValueError("Each acceptance condition needs a list of check IDs.")
    if not all(key.strip() and strings(command) for key, command in checks.items()):
        raise ValueError("Each check needs a command and arguments as a JSON array.")

    task = TaskSpec(data["task_id"], data["version"], data["scope"], tuple(requirements))
    plan = VerificationPlan(
        sha256(raw).hexdigest(),
        tuple((key, tuple(ids)) for key, ids in requirements.items()),
    )
    return task, plan, {key: tuple(command) for key, command in checks.items()}


def snapshot_matches(checkout: Path, commit: str) -> bool:
    return git(checkout, "rev-parse", "HEAD") == commit and not git(
        checkout, "status", "--porcelain=v1", "--untracked-files=all",
        "--ignore-submodules=none",
    )


def run_check(
    checkout: Path, commit: str, argv: tuple[str, ...], timeout: float, log: Path
) -> tuple[Verdict, str]:
    with log.open("wb") as output:
        output.write(f"Command: {json.dumps(argv, ensure_ascii=False)}\n".encode())
        output.flush()
        if not snapshot_matches(checkout, commit):
            output.write(b"NOT_RUN: the checkout differs from the selected commit.\n")
            return Verdict.NOT_RUN, log.name

        try:
            result = subprocess.run(
                argv, cwd=checkout, stdout=output, stderr=subprocess.STDOUT, timeout=timeout
            )
        except OSError as error:
            output.write(f"\nNOT_RUN: {error}\n".encode())
            return Verdict.NOT_RUN, log.name
        except subprocess.TimeoutExpired:
            output.write(f"\nFAIL: timed out after {timeout:g} seconds.\n".encode())
            return Verdict.FAIL, log.name

        output.write(f"\nExit code: {result.returncode}\n".encode())
        if not snapshot_matches(checkout, commit):
            output.write(b"FAIL: the check changed the verified checkout.\n")
            return Verdict.FAIL, log.name
        verdict = Verdict.PASS if result.returncode == 0 else Verdict.FAIL
        return verdict, log.name


def verify(directory: Path, revision: str, plan_path: str, timeout: float) -> tuple[Attempt, Path]:
    root = Path(git(directory, "rev-parse", "--show-toplevel"))
    commit = git(root, "rev-parse", "--verify", "--end-of-options", f"{revision}^{{commit}}")
    common_git_dir = Path(git(root, "rev-parse", "--path-format=absolute", "--git-common-dir"))
    runs = common_git_dir / "rosetta" / "runs"
    runs.mkdir(parents=True, exist_ok=True)

    with TemporaryDirectory(prefix="rosetta-worktree-") as workspace:
        checkout = Path(workspace).resolve() / "checkout"
        git(root, "worktree", "add", "--detach", str(checkout), commit)
        try:
            task, plan, commands = load_plan(checkout, plan_path)
            with TemporaryDirectory(prefix=".pending-", dir=runs) as pending:
                evidence = Path(pending)

                def check_command(key: str, number: int):
                    def check(_snapshot: bytes) -> tuple[Verdict, str]:
                        return run_check(
                            checkout, commit, commands[key], timeout,
                            evidence / f"check-{number}.log",
                        )
                    return check

                attempt = run(
                    task, plan, lambda _task: commit.encode("ascii"),
                    {key: check_command(key, number) for number, key in enumerate(commands, 1)},
                )
                record = {
                    **asdict(attempt),
                    "commit": commit,
                    "plan_path": plan_path,
                    "checks": commands,
                }
                (evidence / "attempt.json").write_text(
                    json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
                )
                destination = runs / attempt.attempt_id
                evidence.rename(destination)
        finally:
            git(root, "worktree", "remove", "--force", str(checkout))
    return attempt, destination / "attempt.json"
