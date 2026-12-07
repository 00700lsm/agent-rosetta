"""Install and safely update project-local coding-agent adapters."""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
from pathlib import Path
from typing import Any

from . import __version__
from .templates import FILES as HARNESS_FILES

MANIFEST = Path(".harness/agent-install.json")
BEGIN = "<!-- agent-rosetta:begin -->"
END = "<!-- agent-rosetta:end -->"
PROFILES = {"generic", "codex", "opencode", "claude", "cursor", "gemini", "copilot"}

SKILL = """---
name: rosetta
description: Start and coordinate an intent-preserving development task. Use when the user asks to implement, fix, refactor, or change this project; invoke with /rosetta start.
---

# /rosetta

This skill is the single user-facing entry point for the agent-rosetta workflow.

## Commands

- `/rosetta start` — create or continue a development task from the user's request.
- `/rosetta status` — show active tasks, current phase, blockers, and next actions.
- `/rosetta next` — select the highest-priority active task and continue its next actionable step.
- `/rosetta tasks` — list active tasks; include completed work when explicitly requested.

Treat these as user-facing actions of one Skill, not separate workflows. Do not ask the user to run lower-level scan/design/impact/context commands. Use the local CLI task utilities to read or update persistent task metadata when available.

## Command routing

Read the command argument after `/rosetta`:
- `status`: provide a read-only snapshot; do not change files or task state.
- `tasks`: list active tasks and identify blocked or stale work.
- `next`: select the highest-priority unblocked task, inspect its artifacts, then continue its next action when authorized. If all tasks are blocked, explain the blockers instead of pretending there is an actionable task.
- `start` or no argument: follow the Start procedure below. If the user describes a follow-up, resume the matching work item instead of creating a duplicate.


## Start procedure

1. Read `.harness/00_static/rail.md` and the relevant project instructions.
2. Load `references/start.md`; load BDD/SDD/DDD/verification references when relevant.
3. Determine whether this is a new task or continuation. Reuse the existing work item when the intent is continuous; do not create a new work ID for every follow-up.
4. Create or update `.harness/03_work/<work-id>/task.json` through `rosetta task create/update`. Keep title, status, priority, next_action, and blocked_reason current. Preserve the original request in `requirements.md`.
5. Orchestrate Requirement → Design → Review → Route → Context → Implement → Verify → Record. Update task status at phase transitions and after blockers or verification outcomes.
6. Stop for user input only when a material ambiguity or explicit design approval is required. Do not implement a design that has not been approved.
7. Report what changed, current task state, next action, what was actually verified, and what remains unresolved.

## Operating rules

- `status`: run `rosetta status` and explain current phase, blockers, and next action. Do not modify task state.
- `next`: run `rosetta next`, inspect the selected task's artifacts and repository state, then continue only if the next action is clear and authorized.
- `tasks`: run `rosetta tasks`; show active tasks by priority and state. Include closed tasks only when asked.
- After a meaningful phase transition, update task metadata with `rosetta task update`. Use `blocked` with a concrete `--blocked-reason` when progress depends on user input or an external condition. Clear the blocker when unblocked.
- Mark `completed` only after implementation and relevant verification are finished; otherwise use `verifying`, `blocked`, or `in_progress` accurately.
- Choose a stable, concise work ID. Reuse the active work item when the user is continuing it; do not create a new one for every message.
- Ask one focused question when missing information changes business meaning, acceptance criteria, security, permissions, or causes an irreversible side effect. Otherwise choose the smallest safe option and record the assumption.
- Never fabricate requirements, approvals, test results, source references, or runtime behavior.
- Do not manually edit generated files under `.harness/02_generated/`.
- Preserve unrelated user changes and keep implementation within the approved scope.
- Distinguish structural validation from semantic correctness. Never claim verification unless the relevant checks actually ran.
- If the CLI is unavailable, perform the workflow manually where possible and state which structural checks could not run.

## CLI boundary

The CLI commands `scan`, `design validate/approve`, `impact validate`, and `context` are implementation utilities for the agent. Invoke them as needed; they are not a checklist for the user.

Use `uvx --from git+https://github.com/00700lsm/agent-rosetta.git rosetta <command>` in a target project. When developing agent-rosetta itself, use `uv run rosetta <command>` after `uv sync --extra dev`.
"""

AGENT_BLOCK = f"""{BEGIN}
## agent-rosetta

For feature work, bug fixes, refactoring, and behavior changes, invoke
`/rosetta start` and follow .agents/skills/rosetta/SKILL.md.

The Skill coordinates the full workflow. Do not ask the user to run internal
scan, design, impact, or context CLI commands.
{END}"""

CLAUDE_BLOCK = f"""{BEGIN}
# agent-rosetta shared instructions

@AGENTS.md

For feature work, invoke `/rosetta start` using
.claude/skills/rosetta/SKILL.md.
{END}"""

GEMINI_BLOCK = f"""{BEGIN}
# agent-rosetta shared instructions

@./AGENTS.md

For feature work, invoke `/rosetta start` using
.agents/skills/rosetta/SKILL.md.
{END}"""

COPILOT_BLOCK = f"""{BEGIN}
# agent-rosetta

Follow the repository's root AGENTS.md as the shared development contract.
For feature work, bug fixes, refactoring, and behavior changes, invoke
`/rosetta start` and follow .agents/skills/rosetta/SKILL.md.

Preserve the user's original intent, surface material ambiguity, keep changes
within the approved scope, and report only verification that actually ran.
{END}"""

CURSOR_RULE = """---
description: Intent-preserving development workflow for this repository
alwaysApply: true
---

Follow the root AGENTS.md as the shared project instruction file.

For feature work, bug fixes, refactoring, and behavior changes, invoke
`/rosetta start` and follow .agents/skills/rosetta/SKILL.md.
Preserve user intent, surface material ambiguity, avoid unrelated changes,
and report verification evidence honestly.
"""

def _digest(content: str) -> str:
    return hashlib.sha256(content.replace("\r\n", "\n").encode("utf-8")).hexdigest()

def _safe_target(root: Path, relative: str) -> Path:
    target = root / relative
    current = root
    for part in Path(relative).parts:
        current = current / part
        if current.is_symlink():
            raise ValueError(f"Refusing to write through symlink: {relative}")
    return target

def _atomic_write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary_name = tempfile.mkstemp(prefix=".rosetta-", suffix=".tmp", dir=path.parent)
    temporary = Path(temporary_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(content)
        os.replace(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink()

def _load_manifest(root: Path) -> dict[str, Any]:
    path = _safe_target(root, MANIFEST.as_posix())
    if not path.exists():
        return {"schema_version": 1, "version": None, "profiles": [], "files": {}, "blocks": {}}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ValueError(f"Cannot read agent installation manifest: {exc}") from exc
    if (not isinstance(data, dict) or data.get("schema_version") != 1
            or not isinstance(data.get("files"), dict)
            or not isinstance(data.get("blocks"), dict)
            or not isinstance(data.get("profiles", []), list)):
        raise ValueError("Invalid .harness/agent-install.json format")
    for mapping in (data["files"], data["blocks"]):
        for key, value in mapping.items():
            if (not isinstance(key, str) or not isinstance(value, str)
                    or len(value) != 64 or any(c not in "0123456789abcdef" for c in value)):
                raise ValueError("Invalid hash in agent installation manifest")
    data.setdefault("profiles", [])
    return data

def _extract_block(content: str) -> str | None:
    start, end = content.find(BEGIN), content.find(END)
    if start < 0 and end < 0:
        return None
    if start < 0 or end < start or content.find(BEGIN, start + len(BEGIN)) >= 0:
        raise ValueError("Malformed agent-rosetta managed block")
    if content.find(END, end + len(END)) >= 0:
        raise ValueError("Duplicate agent-rosetta managed block")
    return content[start:end + len(END)]

def _merge_block(existing: str, block: str) -> str:
    current = _extract_block(existing)
    if current is None:
        separator = "" if not existing or existing.endswith("\n") else "\n"
        return existing + separator + "\n" + block + "\n"
    return existing.replace(current, block, 1)

REFERENCE_FILES = {
    "start.md": """# Start — Orchestration

## Purpose

Run one coherent task from the user's request to recorded verification. The user should not need to coordinate the internal CLI commands.

## Task lifecycle

Each work item has a `task.json` beside its requirements and design artifacts. Treat it as the current operational snapshot; `ledger.jsonl` remains the append-only event history.

Statuses:
- `planned`: task captured, not yet designed.
- `designing`: requirements and BDD/SDD are being prepared.
- `awaiting_approval`: design is waiting for explicit user approval.
- `ready`: approved and routed; ready to implement.
- `in_progress`: implementation is underway.
- `blocked`: progress requires a user decision or external condition; record why.
- `verifying`: implementation is complete and checks are running.
- `completed`: approved scope implemented and relevant verification completed.
- `cancelled`: user explicitly stopped the task.

Priorities are `low`, `normal`, `high`, and `urgent`. Keep `next_action` concrete and executable, not a vague phase label. Keep `blocked_reason` populated only while status is `blocked`.

Phase mapping:
- Task captured → `planned`
- Requirements/BDD/SDD being prepared → `designing`
- Design presented for user decision → `awaiting_approval`
- Design approved and impact/context prepared → `ready`
- Code changes underway → `in_progress`
- Waiting for a user decision or external dependency → `blocked`
- Tests and behavior checks underway → `verifying`
- Approved scope delivered and relevant checks completed → `completed`

Use:
- `rosetta task create --work-id <id> --title <title>` for a new task.
- `rosetta task update --work-id <id> --status <status> --next-action <action>` after meaningful transitions.
- `rosetta status [--work-id <id>]` for a read-only status view.
- `rosetta tasks` to list active work.
- `rosetta next [--work-id <id>]` to identify the next active task.

For older work folders without `task.json`, the CLI infers a provisional status from existing artifacts. Do not treat inferred status as authoritative; create metadata when the task is resumed.

## 1. Requirement

- Identify whether this is a new task or a continuation. Reuse the existing work item when the intent is continuous.
- Preserve the user's request verbatim in `.harness/03_work/<work-id>/requirements.md`; retain relevant follow-up clarifications as dated/additional entries rather than silently rewriting the original.
- Read only relevant static rules, technical specs, and domain flows. Treat absent information as unknown.

## 2. Design

- Convert the request into an outcome, scope, exclusions, constraints, and observable BDD scenarios.
- Include normal, boundary, failure, permission, and regression paths where applicable.
- Separate confirmed facts, assumptions, proposed decisions, and open questions.
- Ask one focused question if an unresolved point changes business meaning, acceptance criteria, security, permissions, data loss, or irreversible side effects.
- Create/update `design_spec.json`; run `rosetta design validate` when available. A structurally valid document is not proof that its meaning is correct.

## 3. Review gate

Present the design and unresolved decisions in plain language. Do not begin implementation until the user explicitly approves the design. After approval, record the approval through `rosetta design approve` when available. Never manufacture approval or approver identity; if the CLI requires an actor label and no identity is available, use a transparent role label such as `user` and explain that it records the approval role, not an authenticated identity.

If the user requests a small, purely mechanical change and the project's rail explicitly permits a lightweight path, keep the design proportionate; do not silently skip a required approval gate.

## 4. Route

- Inspect current code, tests, interfaces, and relevant `.harness/01_specs/` and `.harness/01_domains/` entries.
- Run `rosetta scan` when generated analysis is missing or stale and the scanner supports the language. Current static scanner coverage is Python AST only.
- Treat scan output as observations, not requirements or proof of runtime behavior.
- Select concrete targets, dependencies, contracts, exclusions, and verification commands.

## 5. Context

Create/update `impact_brief.json` with the selected scope and references. Run `rosetta impact validate` and `rosetta context` when available. Use the resulting manifest to understand what was included; do not assume it contains every relevant fact. If CLI tooling is unavailable, assemble the minimal context manually and record the limitation.

## 6. Implement

- Make the smallest change that satisfies the approved scenarios.
- Preserve existing conventions and unrelated work.
- Do not expand scope without explaining why and obtaining approval when the expansion changes intent.
- Add or update tests that correspond to the approved scenarios.

## 7. Verify

Run relevant automated tests, static checks, and targeted runtime checks. Compare results against every approved scenario, including negative paths and regressions. Report passed, failed, skipped, and blocked checks separately. See `verify.md`.

## 8. Record

Append meaningful decisions, approvals, assumptions, implementation summary, commands, outcomes, failures, and remaining uncertainty to `ledger.jsonl`. Do not rewrite history to make a failed or skipped check look successful.

## Completion report

Summarize:
- behavior delivered and files/areas changed;
- approved scenarios and their verification status;
- commands actually executed and results;
- unresolved risks, assumptions, or follow-up work.
""",
    "bdd.md": """# BDD — Behavior Specification

## Goal

Describe externally observable behavior in the user's domain language before choosing implementation details.

## Scenario format

Use Given / When / Then:

- **Given**: relevant initial state and preconditions.
- **When**: user or system action.
- **Then**: observable outcome, including persisted state or emitted side effects when relevant.

Prefer one behavior per scenario. Use concrete examples and avoid implementation-specific assertions unless they are part of an explicit technical constraint.

## Coverage prompts

Consider:
- successful and unsuccessful paths;
- empty, missing, malformed, duplicate, and boundary inputs;
- authorization and role differences;
- state transitions and repeated requests;
- external dependency failure and retry behavior;
- concurrency or ordering where meaningful;
- data persistence, rollback, and side effects;
- compatibility and regression behavior.

## Traceability

Every material requirement should map to one or more scenarios. Every scenario should map to an implementation target and a verification method. Mark any unmapped item explicitly; do not invent coverage.

## Uncertainty

Label content as:
- Confirmed — supported by user input or inspected project evidence.
- Assumption — a reversible interpretation chosen to proceed.
- Proposal — a design choice awaiting user approval.
- Open question — cannot safely be resolved without user input.

BDD scenarios are an executable-specification aid, not a guarantee that tests fully represent business intent.
""",
    "sdd.md": """# SDD — Design Specification

## Purpose

Translate approved behavior into a concise, reviewable design without prematurely committing to unnecessary implementation details.

## Required sections

1. Objective and non-goals
2. Scope and exclusions
3. BDD scenario references
4. Relevant existing components and evidence
5. Proposed behavior and component responsibilities
6. Data and state changes
7. Interfaces, contracts, and compatibility
8. Failure handling and side effects
9. Security and permission considerations
10. Migration or rollout considerations, when applicable
11. Verification plan
12. Assumptions and unresolved decisions

## Design rules

- Prefer existing project patterns unless evidence shows they are unsuitable.
- Distinguish current-state observations from proposed changes.
- Record affected interfaces and consumers; do not assume a local change is isolated.
- Keep design proportional to risk and scope.
- Do not treat a generated symbol/dependency report as a complete architecture model.
- Do not claim formal proof from structural validation.

The design is a proposal until the user approves it. Changes to approved behavior require renewed review when they materially alter scope or outcomes.
""",
    "ddd.md": """# DDD — Domain and Flow Modeling

## Purpose

Preserve the meaning and relationships of the target product's domain independently from the sequence used to implement changes.

## Domain Flow

Describe how the product or business process should behave:
- actors and responsibilities;
- domain concepts and their meanings;
- lifecycle/state transitions;
- business rules and invariants;
- events, commands, and observable outcomes;
- relationships and dependencies between concepts;
- exceptional and prohibited transitions.

Use the vocabulary already established by the project. Identify synonyms or ambiguous terms rather than silently merging concepts.

## Contracts

Capture stable expectations between components or external parties:
- inputs and outputs;
- preconditions and postconditions;
- invariants;
- error behavior;
- compatibility expectations;
- mapping from domain behavior to code symbols, where evidence exists.

## Boundaries

- Domain Flow describes product behavior.
- Development Rail describes the order and control of development work.
- A knowledge graph records entities and relations; an ontology additionally formalizes concepts, categories, and constraints. Do not label a simple relation map as a formal ontology.
- Model only what is useful and supported by evidence. Do not create abstractions for their own sake.

When code and domain documentation disagree, report the discrepancy and seek a decision if it affects intended behavior.
""",
    "verify.md": """# Verification — Evidence and Limits

## Verification layers

1. **Structural** — required files, schemas, references, and artifact shape.
2. **Static** — linting, type checks, dependency checks, and code analysis.
3. **Unit** — isolated functions and domain rules.
4. **Integration** — interactions between components, storage, and external services.
5. **Behavioral** — each approved BDD scenario against actual behavior.
6. **Regression** — existing behavior and compatibility not intended to change.

Choose only layers relevant to the change, but explain important omissions.

## Evidence rules

- Execute commands; do not infer success from configuration or source inspection.
- Capture exact commands, exit status, and meaningful output in the work ledger.
- Distinguish PASS, FAIL, SKIPPED, and BLOCKED.
- If a test cannot run due to environment or missing dependencies, report that limitation.
- A passing test suite does not prove all business behavior is correct.
- Structural validation, static scanning, and approval hashes are not semantic proof or authenticated signatures.
- Do not claim coverage for scenarios that have no corresponding test or observed manual check.

## Completion criteria

A task is complete only when the approved scope is implemented, relevant verification has been run or explicitly marked blocked/skipped, and remaining uncertainty is visible to the user.
"""
}

def _skill_tree() -> dict[str, str]:
    return {
        ".agents/skills/rosetta/SKILL.md": SKILL,
        **{f".agents/skills/rosetta/references/{name}": content for name, content in REFERENCE_FILES.items()},
    }

def _desired(profiles: set[str]) -> tuple[dict[str, str], dict[str, str]]:
    files = {f".harness/{path}": content for path, content in HARNESS_FILES.items()}
    skill_files = _skill_tree()
    files.update(skill_files)
    if "claude" in profiles:
        files.update({path.replace(".agents/skills/", ".claude/skills/"): content for path, content in skill_files.items()})
    if "cursor" in profiles:
        files[".cursor/rules/rosetta.mdc"] = CURSOR_RULE
        files.update({path.replace(".agents/skills/", ".cursor/skills/"): content for path, content in skill_files.items()})
    if "copilot" in profiles:
        files.update({path.replace(".agents/skills/", ".github/skills/"): content for path, content in skill_files.items()})
    blocks = {"AGENTS.md": AGENT_BLOCK}
    if "claude" in profiles:
        blocks["CLAUDE.md"] = CLAUDE_BLOCK
    if "gemini" in profiles:
        blocks["GEMINI.md"] = GEMINI_BLOCK
    if "copilot" in profiles:
        blocks[".github/copilot-instructions.md"] = COPILOT_BLOCK
    return files, blocks

def _resolve_profiles(value: str | list[str] | None) -> set[str]:
    if value is None or value == "all":
        return set(PROFILES)
    if isinstance(value, str):
        values = {part.strip().lower() for part in value.split(",") if part.strip()}
    else:
        values = {str(part).strip().lower() for part in value}
    unknown = values - PROFILES
    if unknown:
        raise ValueError("Unknown agent profile(s): " + ", ".join(sorted(unknown)))
    return values

def install_agents(root: Path, profiles: str | list[str] | None = None, *, dry_run: bool = False) -> dict[str, Any]:
    """Install/update managed project adapters without overwriting user edits."""
    root = Path(root).resolve()
    if not root.is_dir():
        raise ValueError(f"Project directory does not exist: {root}")
    selected = _resolve_profiles(profiles)
    state = _load_manifest(root)
    files, blocks = _desired(selected)
    actions: list[dict[str, str]] = []
    next_files = dict(state["files"])
    next_blocks = dict(state["blocks"])
    writes: dict[str, str] = {}

    for relative, desired in files.items():
        target = _safe_target(root, relative)
        wanted = _digest(desired)
        if target.exists():
            if not target.is_file():
                actions.append({"path": relative, "action": "CONFLICT", "reason": "target is not a regular file"})
                continue
            actual = _digest(target.read_text(encoding="utf-8"))
            expected = state["files"].get(relative)
            if actual == wanted:
                actions.append({"path": relative, "action": "CURRENT", "reason": "already current"})
                next_files[relative] = wanted
            elif expected is not None and actual == expected:
                actions.append({"path": relative, "action": "UPDATE", "reason": "matches previously installed version"})
                writes[relative] = desired
                next_files[relative] = wanted
            elif expected is None:
                actions.append({"path": relative, "action": "CONFLICT", "reason": "pre-existing file is not a known template"})
            else:
                actions.append({"path": relative, "action": "CONFLICT", "reason": "user-edited managed file preserved"})
        else:
            if relative in state["files"]:
                actions.append({"path": relative, "action": "ABSENT", "reason": "previously managed file was removed; deletion preserved"})
            else:
                actions.append({"path": relative, "action": "INSTALL", "reason": "new managed file"})
                writes[relative] = desired
                next_files[relative] = wanted

    for relative, desired_block in blocks.items():
        target = _safe_target(root, relative)
        wanted = _digest(desired_block)
        if target.exists():
            if not target.is_file():
                actions.append({"path": relative, "action": "CONFLICT", "reason": "target is not a regular file"})
                continue
            content = target.read_text(encoding="utf-8")
            try:
                current_block = _extract_block(content)
            except ValueError as exc:
                actions.append({"path": relative, "action": "CONFLICT", "reason": str(exc)})
                continue
            if current_block is None:
                if relative in state["blocks"]:
                    actions.append({"path": relative, "action": "ABSENT", "reason": "previously managed block was removed; deletion preserved"})
                else:
                    updated = _merge_block(content, desired_block)
                    actions.append({"path": relative, "action": "INSTALL", "reason": "managed block appended; existing content preserved"})
                    writes[relative] = updated
                    next_blocks[relative] = wanted
            elif _digest(current_block) == wanted:
                actions.append({"path": relative, "action": "CURRENT", "reason": "managed block already current"})
                next_blocks[relative] = wanted
            elif next_blocks.get(relative) == _digest(current_block):
                actions.append({"path": relative, "action": "UPDATE", "reason": "managed block matches previous version"})
                writes[relative] = _merge_block(content, desired_block)
                next_blocks[relative] = wanted
            else:
                actions.append({"path": relative, "action": "CONFLICT", "reason": "managed block was edited; preserved"})
        else:
            if relative in state["blocks"]:
                actions.append({"path": relative, "action": "ABSENT", "reason": "previously managed instruction file was removed; deletion preserved"})
            else:
                actions.append({"path": relative, "action": "INSTALL", "reason": "new instruction file"})
                writes[relative] = desired_block + "\n"
                next_blocks[relative] = wanted

    if not dry_run:
        for relative, content in writes.items():
            _atomic_write(_safe_target(root, relative), content)
        state.update({
            "schema_version": 1,
            "version": __version__,
            "profiles": sorted(selected),
            "files": next_files,
            "blocks": next_blocks,
        })
        manifest_path = _safe_target(root, MANIFEST.as_posix())
        _atomic_write(manifest_path, json.dumps(state, ensure_ascii=False, indent=2, sort_keys=True) + "\n")

    return {
        "dry_run": dry_run,
        "profiles": sorted(selected),
        "actions": actions,
        "installed": sum(item["action"] in {"INSTALL", "UPDATE"} for item in actions),
        "conflicts": sum(item["action"] == "CONFLICT" for item in actions),
        "version": __version__,
    }

def update_agents(root: Path, profiles: str | list[str] | None = None, *, dry_run: bool = False) -> dict[str, Any]:
    """Update the previously selected profiles, defaulting to the manifest."""
    root = Path(root).resolve()
    if not (root / ".harness").is_dir():
        raise ValueError("agent-rosetta is not initialized in this project; run rosetta init first")
    state = _load_manifest(root)
    selected = profiles if profiles is not None else state.get("profiles") or "all"
    return install_agents(root, selected, dry_run=dry_run)
