from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .agent_setup import install_agents, install_local_cli, update_agents
from .core import (
    assemble_context, root_path, validate_impact, work_path,
)
from .init_project import initialize
from .scanner import write_scan
from .specs import approve_specs, build_graph, impact_specs, write_graph
from .tasks import create_task, format_task, get_task, list_tasks, next_task, update_task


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
    init.add_argument("--no-local-cli", action="store_true", help="Skip creating .harness/.venv project-local CLI")

    update = commands.add_parser("update", help="Safely update project-local harness and agent files")
    update.add_argument("--root", type=Path, default=Path.cwd(), help="Target project root")
    update.add_argument("--agents", help="Override installed agent profiles (comma-separated)")
    update.add_argument("--dry-run", action="store_true", help="Preview without writing files")
    update.add_argument("--no-local-cli", action="store_true", help="Skip updating .harness/.venv project-local CLI")

    scan = commands.add_parser("scan", help="Internal utility: scan statically observable Python code")
    scan.add_argument("--root", type=Path, default=Path.cwd())

    spec = commands.add_parser("spec", help="Manage project specification graph")
    spec_actions = spec.add_subparsers(dest="action", required=True)
    spec_validate = spec_actions.add_parser("validate", help="Validate specification metadata and dependency DAG")
    spec_validate.add_argument("--root", type=Path, default=Path.cwd())
    spec_graph = spec_actions.add_parser("graph", help="Generate graph.json from Markdown frontmatter")
    spec_graph.add_argument("--root", type=Path, default=Path.cwd())
    spec_impact = spec_actions.add_parser("impact", help="List downstream specifications affected by a change")
    spec_impact.add_argument("--id", required=True)
    spec_impact.add_argument("--root", type=Path, default=Path.cwd())
    spec_approve = spec_actions.add_parser("approve", help="Mark selected specs and their depends_on prerequisites as approved")
    spec_approve.add_argument("--id", action="append", dest="ids", default=[], help="Specification ID to approve (repeatable)")
    spec_approve.add_argument("--work-id", help="Approve spec_ids from work item impact_brief.json")
    spec_approve.add_argument("--dry-run", action="store_true", help="Preview specs that would be approved")
    spec_approve.add_argument("--root", type=Path, default=Path.cwd())

    impact = commands.add_parser("impact", help="Internal utility: validate impact references")
    impact_actions = impact.add_subparsers(dest="action", required=True)
    impact_validate = impact_actions.add_parser("validate", help="Validate impact brief")
    impact_validate.add_argument("--work-id", required=True)
    impact_validate.add_argument("--root", type=Path, default=Path.cwd())

    context = commands.add_parser("context", help="Internal utility: assemble approved task context")
    context.add_argument("--work-id", required=True)
    context.add_argument("--root", type=Path, default=Path.cwd())
    context.add_argument("--token-budget", type=int)
    context.add_argument("--no-references", action="store_true", help="Exclude 1-hop referenced specifications")
    context.add_argument("--max-depth", type=int, help="Max depends_on depth for full-text inclusion")


    status = commands.add_parser("status", help="Show the current task or active task overview")
    status.add_argument("--work-id")
    status.add_argument("--root", type=Path, default=Path.cwd())

    tasks = commands.add_parser("tasks", help="List active tasks")
    tasks.add_argument("--all", action="store_true", help="Include completed and cancelled tasks")
    tasks.add_argument("--root", type=Path, default=Path.cwd())

    next_cmd = commands.add_parser("next", help="Suggest the next actionable task")
    next_cmd.add_argument("--work-id")
    next_cmd.add_argument("--root", type=Path, default=Path.cwd())

    task = commands.add_parser("task", help="Manage persistent task metadata")
    task_actions = task.add_subparsers(dest="action", required=True)
    task_create = task_actions.add_parser("create", help="Create a task record")
    task_create.add_argument("--work-id", required=True)
    task_create.add_argument("--title", default="")
    task_create.add_argument("--priority", choices=("low", "normal", "high", "urgent"), default="normal")
    task_create.add_argument("--root", type=Path, default=Path.cwd())
    task_update = task_actions.add_parser("update", help="Update task status and next action")
    task_update.add_argument("--work-id", required=True)
    task_update.add_argument("--title")
    task_update.add_argument("--status", choices=("planned", "designing", "awaiting_approval", "ready", "in_progress", "blocked", "verifying", "completed", "cancelled"))
    task_update.add_argument("--priority", choices=("low", "normal", "high", "urgent"))
    task_update.add_argument("--next-action")
    task_update.add_argument("--blocked-reason")
    task_update.add_argument("--root", type=Path, default=Path.cwd())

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
            print(f"Initialized project: {root}")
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

        if args.command == "scan":
            root = root_path(args.root)
            for path in write_scan(root):
                print(f"created {path.relative_to(root)}")
            return 0

        if args.command == "spec":
            root = root_path(args.root)
            if args.action == "impact":
                affected = impact_specs(root, args.id)
                print(f"Changed: {args.id}")
                print("Downstream review required:")
                sections = (
                    ("depends_on", "[depends_on]"),
                    ("verifies", "[verifies]"),
                    ("implements", "[implements]"),
                    ("references", "[references]"),
                    ("same_domain_unlinked", "[same-domain (unlinked)]"),
                )
                any_found = False
                for key, label in sections:
                    items = affected.get(key, [])
                    if not items:
                        continue
                    any_found = True
                    print(label)
                    for spec_id in items:
                        print(f"- {spec_id}")
                if not any_found:
                    print("- (none)")
                return 0
            if args.action == "approve":
                result = approve_specs(root, spec_ids=args.ids, work_id=args.work_id, dry_run=args.dry_run)
                header = "Approval preview (dry-run):" if result["dry_run"] else "Approved specifications:"
                print(header)
                for spec_id in result["approved"]:
                    print(f"- {spec_id}")
                if not result["approved"]:
                    print("- (none; all selected specs already approved)")
                if result["already_approved"]:
                    print("Already approved:")
                    for spec_id in result["already_approved"]:
                        print(f"- {spec_id}")
                return 0
            if args.action == "graph":
                path, errors, warnings = write_graph(root)
                result = report(errors, warnings)
                if not errors:
                    print(f"Generated: {path.relative_to(root)}")
                return result
            _, errors, warnings = build_graph(root)
            return report(errors, warnings)

        if args.command == "impact":
            errors, warnings = validate_impact(root_path(args.root), args.work_id)
            return report(errors, warnings)

        if args.command == "context":
            if args.token_budget is not None and args.token_budget <= 0:
                parser.error("--token-budget must be positive")
            if args.max_depth is not None and args.max_depth < 0:
                parser.error("--max-depth must be non-negative")
            text, manifest, warnings = assemble_context(
                root_path(args.root),
                args.work_id,
                args.token_budget,
                include_references=not args.no_references,
                max_depth=args.max_depth,
            )
            for warning in warnings:
                print(f"WARN: {warning}", file=sys.stderr)
            print(text, end="")
            print(f"\nManifest: {work_path(root_path(args.root), args.work_id).relative_to(root_path(args.root))}/context_manifest.json", file=sys.stderr)
            print(f"prefix_hash: {manifest['prefix_hash']}", file=sys.stderr)
            return 0


        if args.command == "status":
            root = root_path(args.root)
            if args.work_id:
                print(format_task(get_task(root, args.work_id)))
            else:
                active = list_tasks(root)
                if not active:
                    print("진행 중인 태스크가 없습니다.")
                else:
                    for item in active:
                        print(format_task(item))
                        print()
            return 0

        if args.command == "tasks":
            active = list_tasks(root_path(args.root), include_closed=args.all)
            if not active:
                print("태스크가 없습니다.")
            else:
                for item in active:
                    print(format_task(item))
                    print()
            return 0

        if args.command == "next":
            item = next_task(root_path(args.root), args.work_id)
            if item is None:
                print("진행 가능한 태스크가 없습니다. 차단된 태스크는 status/tasks에서 확인하세요.")
                return 0
            print("다음 진행 제안")
            print(format_task(item))
            return 0

        if args.command == "task":
            root = root_path(args.root)
            if args.action == "create":
                item = create_task(root, args.work_id, args.title, args.priority)
            else:
                item = update_task(
                    root, args.work_id, status=args.status, priority=args.priority,
                    title=args.title, next_action=args.next_action,
                    blocked_reason=args.blocked_reason,
                )
            print(format_task(item))
            return 0

    except (ValueError, OSError, UnicodeError) as exc:
        print(f"rosetta: {exc}", file=sys.stderr)
        return 1
    return 2
