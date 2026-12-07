from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .agent_setup import install_agents, update_agents
from .core import (
    approve_design, assemble_context, root_path, validate_design, validate_impact,
)
from .init_project import initialize
from .scanner import write_scan


def report(errors: list[str], warnings: list[str]) -> int:
    for warning in warnings:
        print(f"WARN: {warning}", file=sys.stderr)
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        print("STRUCTURAL INVALID")
        return 1
    print("STRUCTURAL OK")
    print("Semantic correctness requires human review.")
    return 0


def _print_install_result(result: dict) -> None:
    for item in result["actions"]:
        if item["action"] != "CURRENT":
            print(f"[{item['action']}] {item['path']}: {item['reason']}")
    print(
        f"{'계획' if result['dry_run'] else '적용'} 완료: "
        f"{result['installed']}개 설치/갱신, {result['conflicts']}개 충돌"
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="rosetta", description="Intent-preserving AI coding harness")
    commands = parser.add_subparsers(dest="command", required=True)

    init = commands.add_parser("init", help="Initialize .harness and coding-agent instructions in a project")
    init.add_argument("path", nargs="?", type=Path, default=Path.cwd())
    init.add_argument("--here", action="store_true", help="Initialize current directory")
    init.add_argument(
        "--agents", default="all",
        help="Comma-separated profiles: generic,codex,opencode,claude,cursor,gemini,copilot (default: all)",
    )

    update = commands.add_parser("update", help="Safely update project-local harness and agent files")
    update.add_argument("--root", type=Path, default=Path.cwd(), help="Target project root")
    update.add_argument("--agents", help="Override installed agent profiles (comma-separated)")
    update.add_argument("--dry-run", action="store_true", help="Preview without writing files")

    scan = commands.add_parser("scan", help="Internal utility: scan statically observable Python code")
    scan.add_argument("--root", type=Path, default=Path.cwd())

    design = commands.add_parser("design", help="Internal utility: validate or approve task design")
    design_actions = design.add_subparsers(dest="action", required=True)
    validate = design_actions.add_parser("validate", help="Internal utility: validate design structure")
    validate.add_argument("--work-id", required=True)
    validate.add_argument("--root", type=Path, default=Path.cwd())
    approve = design_actions.add_parser("approve", help="Internal utility: approve current design revision")
    approve.add_argument("--work-id", required=True)
    approve.add_argument("--by", required=True)
    approve.add_argument("--root", type=Path, default=Path.cwd())

    impact = commands.add_parser("impact", help="Internal utility: validate impact references")
    impact_actions = impact.add_subparsers(dest="action", required=True)
    impact_validate = impact_actions.add_parser("validate", help="Validate impact brief")
    impact_validate.add_argument("--work-id", required=True)
    impact_validate.add_argument("--root", type=Path, default=Path.cwd())

    context = commands.add_parser("context", help="Internal utility: assemble approved task context")
    context.add_argument("--work-id", required=True)
    context.add_argument("--root", type=Path, default=Path.cwd())
    context.add_argument("--token-budget", type=int)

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
            print(f"Initialized project: {root}")
            print("The target application does not gain an agent-rosetta runtime dependency.")
            return 1 if result["conflicts"] else 0

        if args.command == "update":
            result = update_agents(root_path(args.root), args.agents, dry_run=args.dry_run)
            _print_install_result(result)
            return 1 if result["conflicts"] else 0

        if args.command == "scan":
            root = root_path(args.root)
            for path in write_scan(root):
                print(f"created {path.relative_to(root)}")
            return 0

        if args.command == "design":
            root = root_path(args.root)
            if args.action == "validate":
                errors, warnings, rev = validate_design(root, args.work_id)
                result = report(errors, warnings)
                if not errors:
                    print(f"spec_revision: {rev}")
                return result
            rev = approve_design(root, args.work_id, args.by)
            print(f"APPROVED spec_revision={rev}")
            return 0

        if args.command == "impact":
            errors, warnings = validate_impact(root_path(args.root), args.work_id)
            return report(errors, warnings)

        if args.command == "context":
            if args.token_budget is not None and args.token_budget <= 0:
                parser.error("--token-budget must be positive")
            text, manifest, warnings = assemble_context(root_path(args.root), args.work_id, args.token_budget)
            for warning in warnings:
                print(f"WARN: {warning}", file=sys.stderr)
            print(text, end="")
            print(f"\nManifest: .harness/03_work/{args.work_id}/context_manifest.json", file=sys.stderr)
            print(f"prefix_hash: {manifest['prefix_hash']}", file=sys.stderr)
            return 0

    except (ValueError, OSError, UnicodeError) as exc:
        print(f"rosetta: {exc}", file=sys.stderr)
        return 1
    return 2
