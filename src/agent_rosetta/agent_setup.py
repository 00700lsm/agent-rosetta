"""Install and safely update project-local coding-agent adapters."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

from . import __version__
from .templates import FILES as HARNESS_FILES

REPO_SPEC = "git+https://github.com/00700lsm/agent-rosetta.git"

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
- `/rosetta revise` — update existing specifications to reflect new/changed requirements or refine business-process flows, with impact analysis and history tracking.
- `/rosetta status` — show active tasks, current phase, blockers, and next actions.
- `/rosetta next` — select the highest-priority active task and continue its next actionable step.
- `/rosetta tasks` — list active tasks; include completed work when explicitly requested.

Treat these as user-facing actions of one Skill, not separate workflows. Do not ask the user to run lower-level scan/spec/impact/context commands. Use the local CLI task utilities to read or update persistent task metadata when available.

## Command routing

Read the command argument after `/rosetta`:
- `status`: provide a read-only snapshot; do not change files or task state.
- `tasks`: list active tasks and identify blocked or stale work.
- `next`: select the highest-priority unblocked task, inspect its artifacts, then continue its next action when authorized. If all tasks are blocked, explain the blockers instead of pretending there is an actionable task.
- `revise`: load `references/revise.md` and update affected specifications for new/changed requirements (with impact analysis, version bump, `status: proposed`, and `## History`) before requesting approval.
- `start` or no argument: follow the Start procedure below. If the user describes a follow-up, resume the matching work item instead of creating a duplicate.


## Start procedure

1. Read `.harness/governance/principles.md` and the relevant project instructions.
2. Load `references/start.md` and `references/verify.md`. Start from the end-to-end business process (BDD perspective) so screens and steps stay cohesive, while authoring separate typed specifications (`requirements`, `data`, `interface`, `technical`, `quality`, `verification`) and keeping decision history.
3. If project-wide baseline specs (`requirements.project.prd`, `technical.project.stack`, `data.project.schema`) are not defined yet, capture the overall PRD / requirements first, inspect the repo, and confirm the baseline tech stack, overall DB schema map, query conventions, and migration strategy (e.g., Flyway, Alembic, Prisma) before refining features into BDD flows.
4. Determine whether this is a new task or continuation. Reuse the existing work item when the intent is continuous; do not create a new work ID for every follow-up.
5. Create or update `.harness/work/<work-id>/task.json` through `rosetta task create/update`. Keep title, status, priority, next_action, and blocked_reason current. Preserve the original request in `requirements.md`.
6. Orchestrate Requirement → Baseline Check → Business Process (BDD) & Typed Specifications → Review/Approval → Route → Context → Implement → Verify → Record. Update task status at phase transitions and after blockers or verification outcomes.
7. Stop for user input only when a material ambiguity or explicit specification approval is required. Do not implement selected specifications unless they and their transitive prerequisites have status: approved.
8. Report what changed, current task state, next action, what was actually verified, and what remains unresolved.

## Operating rules

- `revise`: inspect affected specs via `rosetta spec impact --id <spec-id>`, revise impacted specs (increment `version`, set `status: proposed`, append `## History`), run `rosetta spec validate` and `rosetta spec graph`, and stop for explicit approval before implementing code changes.
- `status`: run `rosetta status` and explain current phase, blockers, and next action. Do not modify task state.
- `next`: run `rosetta next`, inspect the selected task's artifacts and repository state, then continue only if the next action is clear and authorized.
- `tasks`: run `rosetta tasks`; show active tasks by priority and state. Include closed tasks only when asked.
- After a meaningful phase transition, update task metadata with `rosetta task update`. Use `blocked` with a concrete `--blocked-reason` when progress depends on user input or an external condition. Clear the blocker when unblocked.
- Mark `completed` only after implementation and relevant verification are finished; otherwise use `verifying`, `blocked`, or `in_progress` accurately.
- Choose a stable, concise work ID. Reuse the active work item when the user is continuing it; do not create a new one for every message.
- Ask one focused question when missing information changes business meaning, acceptance criteria, security, permissions, or causes an irreversible side effect. Otherwise choose the smallest safe option and record the assumption.
- Never fabricate requirements, approvals, test results, source references, or runtime behavior.
- Do not manually edit generated files under `.harness/generated/`.
- Preserve unrelated user changes and keep implementation within the approved scope.
- Distinguish structural validation from semantic correctness. Never claim verification unless the relevant checks actually ran.
- If the CLI is unavailable, perform the workflow manually where possible and state which structural checks could not run.

## CLI boundary

The CLI commands `scan`, `spec validate/graph/impact/approve`, `impact validate`, and `context` are implementation utilities for the agent. Invoke them as needed; they are not a checklist for the user.

Resolve the CLI binary in this priority order (prefer project-local execution without network calls):
1. Project-local isolated CLI: `.harness/.venv/bin/rosetta <command>` (Windows: `.harness/.venv/Scripts/rosetta.exe`)
2. Active repo development checkout (only when developing agent-rosetta itself): `uv run rosetta <command>`
3. Local PATH binary (if installed): `rosetta <command>`
4. Offline uv cache fallback: `uvx --offline --from git+https://github.com/00700lsm/agent-rosetta.git rosetta <command>`
5. Last resort (only if local cache is empty): `uvx --from git+https://github.com/00700lsm/agent-rosetta.git rosetta <command>`
"""

AGENT_BLOCK = f"""{BEGIN}
## agent-rosetta

For feature work, bug fixes, refactoring, and behavior changes, invoke
`/rosetta start` and follow .agents/skills/rosetta/SKILL.md.

The Skill coordinates the full workflow. Do not ask the user to run internal
scan, spec, impact, or context CLI commands.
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
    "start.md": """# Start — Specification-Driven Workflow

## Purpose

Coordinate one task from the user's request through approved specifications, implementation, verification, and recorded evidence. The workflow is flow-based; it does not require an autonomous agent loop.

## Task lifecycle

Each work item has task metadata beside its original request and task-specific artifacts. Treat task.json as the current operational snapshot and ledger.jsonl as append-only history.

Statuses: planned, designing, awaiting_approval, ready, in_progress, blocked, verifying, completed, cancelled.

## 1. Capture requirements & check project baseline

- Preserve the user's request in the active work directory's requirements.md.
- Identify outcomes, scope, exclusions, constraints, actors, and unresolved questions.
- Separate confirmed facts, assumptions, proposals, and open questions.
- **Project-wide baseline check**: Maintain three project-level master specifications when starting a repository (or update them when overall scope/architecture changes). If they do not exist yet, capture the user's PRD first, inspect existing manifests, config, migration folders, and source code, then ask the user for anything unconfirmed before designing features:
  - Overall PRD (`requirements.project.prd` at `.harness/specifications/requirements/prd.md`): **system purpose (why this system exists & business problem solved)**, **master actor/role & permission table** (including whether features are for all users, guests, or specific roles), overall scope & exclusions, and the master map of core business processes.
  - Tech stack (`technical.project.stack` at `.harness/specifications/technical/stack.md`): language, runtime, framework, architecture/module conventions, build & test tooling.
  - Overall DB & migration (`data.project.schema` at `.harness/specifications/data/schema.md`): database engine, core entity/table map, schema ownership, query style (ORM, query builder, raw SQL), and migration strategy (e.g., Flyway, Liquibase, Alembic, Prisma, SQL scripts), linking to authoritative DDL/migrations.
- Keep task-specific raw requests in `.harness/work/<work-id>/requirements.md` while keeping the project-wide PRD authoritative in `requirements.project.prd`.
- Ask one focused question when ambiguity changes business meaning, security, permissions, data integrity, compatibility, or irreversible side effects.

## 2. Refine PRD into business process (BDD) & typed specifications

Refine the overall PRD (`requirements.project.prd`) into two complementary layers so features stay grounded in a cohesive user/business process instead of becoming fragmented screens or isolated functions:

1. **Business process first (`behavior/`, BDD perspective)**:
   - Refine each core process from `requirements.project.prd` directly into an end-to-end business workflow using four mandatory sections:
     1. **Purpose & target users (Why & Who)**: 1-3 lines stating the business purpose of this process (why users need it and what outcome it achieves), plus the exact target users/roles and their permission scope (e.g., `all users`, `guest`, or canonical roles from `requirements.project.prd` / `quality.security.rbac` such as `PM: edit`, `Group Lead: confirm`, `Executive: read-only`).
     2. **Step-by-step workflow & role handoffs**: who starts, what they do, who takes over next, and where the process ends.
     3. **State-action matrix**: for each business state, what each role can do, what is blocked, and **what next action the UI/system should guide the user toward** (prevents cluttered screens where users do not know what to do next).
     4. **Work-situation BDD scenarios (Given/When/Then)**: describe connected real-world work journeys across steps and roles.
   - **Anti-patterns to avoid in `behavior/`**: Do **not** turn `REQ-01, REQ-02...` into isolated 1:1 CRUD/button test cases, and do **not** mix low-level HTTP/API status codes (e.g., `403`, `409`) into `behavior/`—put API error contracts in `interface/` and technical test cases in `verification/`.
   - Do **not** create a 1:1 `requirements.<domain>.<feature>` file for every `behavior` by default; only split out a feature-level `requirements.*` spec when a complex policy/regulation or shared requirement is depended on by multiple flows.
2. **Supporting typed specifications separately (only what the task needs)**:
   - `requirements/`: outcomes, scope, exclusions, constraints, acceptance obligations
   - `behavior/`: end-to-end business processes, BDD scenarios, state transitions, exceptions
   - `data/`: data ownership, schema constraints, migration strategy (e.g., Flyway, Alembic, Prisma), query conventions
   - `interface/`: API, event, integration, error, and compatibility contracts
   - `technical/`: tech stack, architecture, component responsibilities, runtime and implementation constraints
   - `quality/`: security, performance, reliability, accessibility, UX flow consistency, operations
   - `verification/`: checks and evidence that verify other specifications

Each normative specification must have YAML frontmatter:

```yaml
---
id: behavior.account.login
type: behavior
status: proposed
version: 1
depends_on:
  - requirements.account.login
references: []
implements: []
verifies: []
---
```

- IDs are stable and globally unique.
- `depends_on` lists strict upstream prerequisites (DAG, approval-gated, assembled in topological order). Avoid pointing every feature directly at a large master PRD via `depends_on` if it would cause unnecessary approval lockouts; prefer domain-level requirements for `depends_on` and link `requirements.project.prd` or `data.project.schema` via `references` (or use `--max-depth` when summarizing ancestors).
- `references` links adjacent business processes, shared UX/navigation flows, or cross-cutting rules (cycles allowed, non-blocking, included as 1-hop reference context by default).
- `implements` and `verifies` express realization and verification traceability and participate in reverse impact analysis.
- **Revision history**: Include a concise `## History` section at the bottom of each specification recording date/version, what changed, why, and the related `work_id` whenever a spec is created or revised. Keep `.harness/work/<work-id>/ledger.jsonl` as the append-only execution and approval log.
- Do not create empty speculative specs; create only what the baseline or task needs.

Keep authoritative sources authoritative: link to migrations/DDL, OpenAPI definitions, package manifests, deployment files, and source code rather than duplicating volatile facts in Markdown.

Typed Markdown specifications are the only normative design artifacts. Set status to approved only after explicit user review and approval.

## 3. Validate and review

- Run rosetta spec validate to check metadata, references, and dependency cycles.
- Run rosetta spec graph to generate .harness/graph/graph.json after validation.
- Present material decisions and unresolved questions to the user.
- Do not implement material behavior or architecture changes before explicit approval.
- After the user explicitly approves, run `rosetta spec approve --work-id <work-id>` (or `--id <spec-id>`) to update `status: approved`, refresh `graph.json`, and record the approval in `ledger.jsonl`.
- Structural validity is not semantic correctness.

## 4. Route and assess impact

- Inspect relevant code, tests, and generated observations.
- Select relevant specification IDs in impact_brief.json under spec_ids.
- Run rosetta spec impact --id <spec-id> to inspect downstream specifications when changing an existing specification.
- Run rosetta impact validate and rosetta context when available.
- Context assembly includes selected specifications and their `depends_on` prerequisites in topological order, plus 1-hop `references` in a separate non-normative section by default (use `--no-references` to omit or `--max-depth N` to summarize deep prerequisites). Do not load the entire specification library by default.

## 5. Implement

- Make the smallest change that satisfies approved requirements and behavior.
- Preserve existing conventions and unrelated work.
- Do not expand scope without explaining why and obtaining approval when intent changes.
- Add or update tests corresponding to verification specifications and approved behavior.

## 6. Verify and record

Run relevant structural, static, unit, integration, behavioral, regression, and (for changes involving permissions, state transitions, numeric/financial logic, DB writes, or external input) adversarial/abuse-case BDD checks per `references/verify.md`. Record exact commands and outcomes. Distinguish PASS, FAIL, SKIPPED, and BLOCKED. Never claim semantic proof from graph validation or passing tests alone.

## Completion report

Summarize delivered behavior, specifications changed, implementation areas, verification evidence, and remaining uncertainty.
""",
    "verify.md": """# Verification — Evidence and Limits

## Verification layers

1. **Structural** — required files, schemas, references, and artifact shape.
2. **Static** — linting, type checks, dependency checks, and code analysis.
3. **Unit** — isolated functions and domain rules.
4. **Integration** — interactions between components, storage, and external services.
5. **Behavioral** — each approved behavior specification against actual behavior.
6. **Regression** — existing behavior and compatibility not intended to change.
7. **Adversarial / Abuse-case BDD** — malicious, malformed, or edge-case attempts to break permissions, state integrity, calculations, or inputs.

Choose only layers relevant to the change, but explain important omissions.

## Adversarial / Abuse-case BDD hardening (final pass)

After normal happy-path and behavioral checks pass, run a focused abuse-case BDD pass when the change touches **permissions/roles, state transitions, financial/numeric calculations, DB writes, or external user input** (skip for trivial copy/style-only edits). Record these scenarios under `.harness/specifications/verification/` (linked via `verifies`), not inside `behavior/`.

Check only the categories relevant to the change:
- **Authorization & IDOR**: lower roles calling privileged endpoints directly, or accessing/modifying another user's or group's resource ID.
- **State tampering**: forcing edits/deletes on locked/finalized states (e.g., `CONFIRMED`/closed) or skipping required workflow steps.
- **Boundary & numeric errors**: division by zero, negative/overflow amounts, missing required fields, empty/extreme strings.
- **Concurrency & duplicate submission**: double-clicks or parallel requests attempting duplicate creation or double confirmation.
- **Malicious input & data leakage**: oversized payloads, injection/XSS vectors, or error responses leaking stack traces or sensitive fields.

If any abuse-case scenario exposes a gap, harden the implementation, add a regression test, and re-run verification. Passing abuse-case scenarios reduces real-world defects and security gaps, but does not prove complete security.

## Evidence rules

- Execute commands; do not infer success from configuration or source inspection.
- Capture exact commands, exit status, and meaningful output in the work ledger.
- Distinguish PASS, FAIL, SKIPPED, and BLOCKED.
- If a test cannot run due to environment or missing dependencies, report that limitation.
- A passing test suite does not prove all business behavior is correct.
- Structural validation and static scanning are not semantic proof. The `approved` status records human review; it is not a cryptographic signature.
- Do not claim coverage for scenarios that have no corresponding test or observed manual check.

## Completion criteria

A task is complete only when the approved scope is implemented, relevant verification has been run or explicitly marked blocked/skipped, and remaining uncertainty is visible to the user.
""",
    "revise.md": """# Revise — Updating Existing Specifications

## Purpose

Update existing Markdown specifications under `.harness/specifications/` when requirements are added, changed, or refined (for example, turning a feature checklist into a cohesive business-process BDD spec), without losing prior intent or missing downstream impact.

## 1. Identify target specs & assess impact first

1. Read the user's new or changed requirements and locate the directly affected specification(s).
2. Check whether project-wide baselines (`requirements.project.prd`, `data.project.schema`, `technical.project.stack`) are also affected.
3. Run `rosetta spec impact --id <spec-id>` for each target spec to surface:
   - `[depends_on]` transitive downstream specs
   - `[verifies]`, `[implements]`, `[references]` chained review candidates
   - `[same-domain (unlinked)]` specs in the same domain that may have missing links
4. Do not automatically mark downstream specs stale or rewrite unrelated specs; determine whether their meaning is actually affected.

## 2. Revise specifications cleanly

For each specification that genuinely needs changes:

- Increment `version` in YAML frontmatter (e.g., `1` -> `2`).
- Set `status: proposed` so unapproved revisions cannot silently enter implementation.
- Preserve existing intent and unaffected sections; update only what the change requires.
- If revising a `behavior/` spec, enforce the 4-part business-process structure:
  1. Purpose & target users (why this process exists + exact users/roles & permissions, e.g., all users or canonical roles)
  2. Workflow & role handoffs (who acts, what changes, who takes over next)
  3. State-action matrix (allowed actions, blocked actions, guided next action per state)
  4. Work-situation BDD scenarios (avoid 1:1 `REQ-*` CRUD checklists and keep HTTP status codes in `interface/`)
- Add missing `references` / `depends_on` / `verifies` links if `[same-domain (unlinked)]` revealed a real connection.
- Append a concise entry to `## History` at the bottom of each revised spec: date, new version, `work_id`, what changed, and why.

## 3. Validate, review, and approve

1. Run `rosetta spec validate` and `rosetta spec graph` to verify structural integrity and refresh `.harness/graph/graph.json`.
2. Update task metadata (`rosetta task update --work-id <id> --status awaiting_approval ...`) when part of an active work item.
3. Present a clear diff summary to the user:
   - Which specs were revised (old version -> new version) and why
   - Which downstream or same-domain specs were reviewed and whether they needed changes
   - Any open questions or trade-offs
4. Wait for explicit user approval. Once approved, run `rosetta spec approve --work-id <id>` (or `--id <spec-id>`), then proceed to implementation only if the user requested code changes.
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


def _local_cli_paths(root: Path) -> tuple[Path, Path, Path]:
    venv_dir = _safe_target(root, ".harness/.venv")
    if os.name == "nt":
        return venv_dir, venv_dir / "Scripts" / "python.exe", venv_dir / "Scripts" / "rosetta.exe"
    return venv_dir, venv_dir / "bin" / "python", venv_dir / "bin" / "rosetta"


def _default_cli_source() -> str:
    candidate = Path(__file__).resolve().parents[2]
    if (candidate / "pyproject.toml").is_file() and (candidate / "src" / "agent_rosetta").is_dir():
        return str(candidate)
    return REPO_SPEC


def install_local_cli(root: Path, *, source: str | None = None, dry_run: bool = False) -> dict[str, Any]:
    """Install or update the project-isolated CLI under .harness/.venv."""
    root = Path(root).resolve()
    venv_dir, venv_python, venv_rosetta = _local_cli_paths(root)
    action = "UPDATE" if venv_rosetta.exists() else "INSTALL"
    rel_bin = venv_rosetta.relative_to(root).as_posix()
    install_source = source or _default_cli_source()
    if dry_run:
        return {
            "ok": True,
            "dry_run": True,
            "action": action,
            "path": rel_bin,
            "reason": f"would sync project-local CLI from {install_source}",
        }
    uv_bin = shutil.which("uv")
    if not uv_bin:
        return {
            "ok": False,
            "dry_run": False,
            "action": "SKIP",
            "path": rel_bin,
            "reason": "uv not found on PATH; skipped .harness/.venv setup",
        }
    venv_dir.parent.mkdir(parents=True, exist_ok=True)
    if not venv_python.exists():
        created = subprocess.run([uv_bin, "venv", str(venv_dir)], capture_output=True, text=True)
        if created.returncode != 0:
            return {
                "ok": False,
                "dry_run": False,
                "action": "WARN",
                "path": rel_bin,
                "reason": (created.stderr or created.stdout).strip() or "failed to create .harness/.venv",
            }
    base_cmd = [uv_bin, "pip", "install", "--python", str(venv_python), "--reinstall-package", "agent-rosetta"]
    installed = subprocess.run([*base_cmd, "--offline", install_source], capture_output=True, text=True)
    if installed.returncode != 0:
        installed = subprocess.run([*base_cmd, install_source], capture_output=True, text=True)
    if installed.returncode != 0:
        return {
            "ok": False,
            "dry_run": False,
            "action": "WARN",
            "path": rel_bin,
            "reason": (installed.stderr or installed.stdout).strip() or "failed to install local CLI",
        }
    return {
        "ok": True,
        "dry_run": False,
        "action": action,
        "path": rel_bin,
        "reason": f"project-local CLI ready ({__version__})",
    }
