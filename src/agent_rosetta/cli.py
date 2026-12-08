"""CLI entrypoint for Rosetta Disputatio v1.0 (2-Layer AI Coding Harness)."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .agent_setup import install_agents, install_local_cli, update_agents
from .core import get_active_session, read_json, root_path, session_dir
from .heat import bump_heat, decay_heat, hot_symbols, load_heat
from .init_project import initialize
from .mprotect import LOCK_FILE, check_lock, lock_session
from .precedents import add_precedent, list_precedents
from .tracer import EVIDENCE_FILE, build_blind_bundle, run_trace


def _print_install_result(result: dict) -> None:
    for item in result["actions"]:
        if item["action"] != "CURRENT":
            print(f"[{item['action']}] {item['path']}: {item['reason']}")
    print(
        f"{'계획' if result['dry_run'] else '적용'} 완료: "
        f"{result['installed']}개 설치/갱신, {result['conflicts']}개 충돌"
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="rosetta",
        description="Rosetta Disputatio — Philosopher-Judge 2-Layer AI coding harness",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)

    # Setup commands (preserved from v0.x)
    init = commands.add_parser("init", help="Initialize .rosetta/ and coding-agent adapters in a project")
    init.add_argument("path", nargs="?", type=Path, default=Path.cwd())
    init.add_argument("--here", action="store_true", help="Initialize current directory")
    init.add_argument(
        "--agents",
        default="all",
        help="Comma-separated profiles: generic,codex,opencode,claude,cursor,gemini,copilot (default: all)",
    )
    init.add_argument("--no-local-cli", action="store_true", help="Skip creating .rosetta/.venv project-local CLI")

    update = commands.add_parser("update", help="Safely update project-local adapters and .rosetta/.venv CLI")
    update.add_argument("--root", type=Path, default=Path.cwd(), help="Target project root")
    update.add_argument("--agents", help="Override installed agent profiles (comma-separated)")
    update.add_argument("--dry-run", action="store_true", help="Preview without writing files")
    update.add_argument("--no-local-cli", action="store_true", help="Skip updating .rosetta/.venv project-local CLI")

    # Layer 2: OS mprotect lock & check
    lock_cmd = commands.add_parser("lock", help="Layer 2: Activate R/W symbol lock from a verdict.yaml")
    lock_cmd.add_argument("verdict", type=Path, help="Path to verdict.yaml")
    lock_cmd.add_argument("--session", help="Explicit session ID (defaults to parent folder or task slug)")
    lock_cmd.add_argument("--root", type=Path, default=Path.cwd())

    check_cmd = commands.add_parser("check", help="Layer 2: Verify git diff + AST against PROT_READ symbol lock")
    check_cmd.add_argument("--session", help="Session ID (defaults to active session)")
    check_cmd.add_argument("--base", help="Override base git ref (defaults to lock base_sha or HEAD)")
    check_cmd.add_argument("--allow-tests", action="store_true", help="Allow edits to existing test files outside perm: W")
    check_cmd.add_argument("--no-heat", action="store_true", help="Do not record SEGFAULT into heat.json")
    check_cmd.add_argument("--root", type=Path, default=Path.cwd())

    # Layer 2: Deterministic trace & hard gate
    trace_cmd = commands.add_parser("trace", help="Layer 2: Run pytest with sys.settrace and build evidence.json")
    trace_cmd.add_argument("target", help="Pytest target path or nodeid")
    trace_cmd.add_argument("--session", help="Session ID (defaults to active session)")
    trace_cmd.add_argument("--package", action="append", dest="packages", default=[], help="Restrict trace to package prefix (repeatable)")
    trace_cmd.add_argument("--python", dest="python_bin", help="Python executable used to run pytest")
    trace_cmd.add_argument("--root", type=Path, default=Path.cwd())

    # Layer 1 input: Blind Reverse-BDD isolated bundle
    blind_cmd = commands.add_parser("bundle-blind", help="Layer 1: Output strictly isolated Blind Reverse-BDD input")
    blind_cmd.add_argument("--session", help="Session ID (defaults to active session)")
    blind_cmd.add_argument("--root", type=Path, default=Path.cwd())

    # Layer 1 memory: Common-Law Precedent Book
    prec_cmd = commands.add_parser("precedent", help="Layer 1: Manage .rosetta/precedents.md")
    prec_actions = prec_cmd.add_subparsers(dest="action", required=True)
    prec_add = prec_actions.add_parser("add", help="Append a confirmed 3-line precedent")
    prec_add.add_argument("--fallacy", action="append", dest="fallacies", required=True, help="Fallacy name or number 1-7 (repeatable)")
    prec_add.add_argument("--incident", required=True, help="One-line summary of what went wrong")
    prec_add.add_argument("--principle", required=True, help="One-line confirmed rule to enforce going forward")
    prec_add.add_argument("--golden-test", help="Optional path to golden integration test")
    prec_add.add_argument("--date", help="Optional YYYY-MM-DD override")
    prec_add.add_argument("--root", type=Path, default=Path.cwd())

    prec_list = prec_actions.add_parser("list", help="List recorded precedents")
    prec_list.add_argument("--root", type=Path, default=Path.cwd())

    # Layer 2 optional: Scalar failure heat
    heat_cmd = commands.add_parser("heat", help="Layer 2: Inspect or update symbol failure heat (.rosetta/heat.json)")
    heat_actions = heat_cmd.add_subparsers(dest="action")
    heat_show = heat_actions.add_parser("show", help="Show tracked symbol heat")
    heat_show.add_argument("--root", type=Path, default=Path.cwd())
    heat_bump = heat_actions.add_parser("bump", help="Increment failure heat for a symbol")
    heat_bump.add_argument("--symbol", required=True)
    heat_bump.add_argument("--kind", choices=("segfault", "indictment", "test_fail"), required=True)
    heat_bump.add_argument("--root", type=Path, default=Path.cwd())
    heat_decay = heat_actions.add_parser("decay", help="Decay heat after clean pass")
    heat_decay.add_argument("--symbol", action="append", dest="symbols", required=True)
    heat_decay.add_argument("--root", type=Path, default=Path.cwd())
    heat_cmd.add_argument("--root", type=Path, default=Path.cwd())

    # Status overview
    status_cmd = commands.add_parser("status", help="Show active session, lock, heat alerts, and precedent count")
    status_cmd.add_argument("--session", help="Session ID (defaults to active session)")
    status_cmd.add_argument("--root", type=Path, default=Path.cwd())

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "init":
            target = Path.cwd() if args.here else args.path
            root, statuses = initialize(target)
            for status in statuses:
                print(status)
            result = install_agents(root, args.agents)
            _print_install_result(result)
            if not args.no_local_cli:
                cli_result = install_local_cli(root)
                print(f"[{cli_result['action']}] {cli_result['path']}: {cli_result['reason']}")
            print(f"Initialized Rosetta Disputatio v{__version__} in: {root}")
            print("The target application does not gain an agent-rosetta runtime dependency.")
            return 1 if result["conflicts"] else 0

        if args.command == "update":
            root = root_path(args.root)
            result = update_agents(root, args.agents, dry_run=args.dry_run)
            _print_install_result(result)
            if not args.no_local_cli:
                cli_result = install_local_cli(root, dry_run=args.dry_run)
                print(f"[{cli_result['action']}] {cli_result['path']}: {cli_result['reason']}")
            return 1 if result["conflicts"] else 0

        if args.command == "lock":
            root = root_path(args.root)
            out = lock_session(root, args.verdict, session_id=args.session)
            lock_data = out["lock"]
            for warning in out["warnings"]:
                print(f"WARN: {warning}", file=sys.stderr)
            print(f"LOCK ACTIVE: session={lock_data['session_id']}")
            print(f"Verdict: {lock_data['verdict_path']}")
            print("PROT_WRITE (W): " + (", ".join(lock_data["writable_symbols"]) or "(none)"))
            if lock_data["required_calls"]:
                print("Required calls (R): " + ", ".join(lock_data["required_calls"]))
            if lock_data["heat_alerts"]:
                print("HEAT ALERT (mandatory Advocatus Diaboli):", file=sys.stderr)
                for sym, score in lock_data["heat_alerts"].items():
                    print(f"  - {sym}: heat={score}", file=sys.stderr)
            return 0

        if args.command == "check":
            root = root_path(args.root)
            result = check_lock(
                root,
                session_id=args.session,
                base_ref=args.base,
                allow_tests=args.allow_tests,
                record_heat=not args.no_heat,
            )
            if not result["ok"]:
                print(f"SEGFAULT (PAGE FAULT) — session={result['session_id']}", file=sys.stderr)
                for item in result["violations"]:
                    print(
                        f"  - {item['file']} ({item['lines']}) [{item['symbol']}]: {item['reason']}",
                        file=sys.stderr,
                    )
                print("Allowed PROT_WRITE (W): " + (", ".join(result["writable_symbols"]) or "(none)"), file=sys.stderr)
                print("Escalate to the Human Judge to expand perm: W in verdict.yaml before editing.", file=sys.stderr)
                return 1
            print(f"MPROTECT OK — session={result['session_id']}")
            return 0

        if args.command == "trace":
            root = root_path(args.root)
            evidence = run_trace(
                root,
                args.target,
                session_id=args.session,
                packages=args.packages,
                python_executable=args.python_bin,
            )
            rel_ev = (session_dir(root, evidence["session_id"]) / EVIDENCE_FILE).relative_to(root).as_posix()
            print(f"Evidence: {rel_ev}")
            print(f"pytest exit_code: {evidence['pytest_exit_code']}")
            print(f"traced tests: {len(evidence['dynamic_traces'])}")
            if evidence["missing_required_calls"]:
                print(
                    "WARN: required causal call(s) not observed: " + ", ".join(evidence["missing_required_calls"]),
                    file=sys.stderr,
                )
            return 0 if evidence["pytest_exit_code"] == 0 else 1

        if args.command == "bundle-blind":
            root = root_path(args.root)
            print(build_blind_bundle(root, session_id=args.session), end="")
            return 0

        if args.command == "precedent":
            root = root_path(args.root)
            if args.action == "add":
                entry = add_precedent(
                    root,
                    fallacies=args.fallacies,
                    incident=args.incident,
                    principle=args.principle,
                    golden_test=args.golden_test,
                    date_str=args.date,
                )
                print(f"Recorded 판례 #{entry['number']:03d} in {entry['path']}")
                return 0
            entries = list_precedents(root)
            if not entries:
                print("기록된 판례가 없습니다 (.rosetta/precedents.md).")
                return 0
            for item in entries:
                print(f"#{item['number']:03d} [{' / '.join(item['fallacies'])}] ({item['date']})")
                print(f"  - 사건: {item['incident']}")
                print(f"  - 확정 원칙: {item['principle']}")
                if item["golden_test"]:
                    print(f"  - 골든 테스트: {item['golden_test']}")
            return 0

        if args.command == "heat":
            root = root_path(args.root)
            action = args.action or "show"
            if action == "bump":
                entry = bump_heat(root, args.symbol, args.kind)
                print(f"{args.symbol}: heat={entry['heat']} (kind={args.kind})")
                return 0
            if action == "decay":
                updated = decay_heat(root, args.symbols)
                if not updated:
                    print("감쇠할 심볼 기록이 없습니다.")
                else:
                    for sym, score in updated.items():
                        print(f"{sym}: heat={score}")
                return 0
            data = load_heat(root)
            symbols = data.get("symbols", {})
            print(f"Heat threshold: {data['threshold']} | decay: {data['decay_factor']}")
            if not symbols:
                print("- (no heat recorded)")
                return 0
            for sym, info in sorted(symbols.items(), key=lambda pair: (-float(pair[1].get("heat", 0.0)), pair[0])):
                flag = " [HOT]" if float(info.get("heat", 0.0)) >= float(data["threshold"]) else ""
                print(
                    f"- {sym}: heat={info.get('heat', 0.0)}{flag} "
                    f"(segfault={info.get('segfaults', 0)}, indictment={info.get('indictments', 0)}, "
                    f"test_fail={info.get('test_failures', 0)}, pass={info.get('passes', 0)})"
                )
            return 0

        if args.command == "status":
            root = root_path(args.root)
            sid = args.session or get_active_session(root)
            precedents = list_precedents(root)
            alerts = hot_symbols(root)
            print(f"Rosetta Disputatio v{__version__}")
            print(f"Active session: {sid or '(none)'}")
            print(f"Precedents: {len(precedents)}")
            print(f"Hot symbols: {len(alerts)}")
            for sym, score in alerts.items():
                print(f"  - {sym}: heat={score}")
            if sid:
                sdir = session_dir(root, sid)
                lock_file = sdir / LOCK_FILE
                if lock_file.is_file():
                    lock_data = read_json(lock_file)
                    print(f"Task: {lock_data.get('task')}")
                    print("PROT_WRITE (W): " + (", ".join(lock_data.get("writable_symbols", [])) or "(none)"))
                print(f"Evidence ready: {'yes' if (sdir / EVIDENCE_FILE).is_file() else 'no'}")
            return 0

    except (ValueError, OSError, UnicodeError) as exc:
        print(f"rosetta: {exc}", file=sys.stderr)
        return 1
    return 2
