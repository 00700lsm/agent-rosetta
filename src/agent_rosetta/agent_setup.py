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
description: Preserve user intent while translating requirements into approved designs, implementation context, code changes, and verification evidence.
---

# agent-rosetta

Use this skill for feature work, bug fixes, refactoring, and changes that may affect user-visible behavior.

## Required workflow

Follow the project Development Rail in .harness/00_static/rail.md:

1. **Requirement** — preserve the user's request verbatim in the work folder's requirements.md. Do not replace it with a paraphrase.
2. **Design** — translate the request into objectives and observable Given/When/Then scenarios. Identify branches, exceptions, dependencies, side effects, and unresolved questions. Separate facts, assumptions, and proposals.
3. **Review** — validate the design structure with the CLI. Do not implement while a blocking question remains or before the design is explicitly approved.
4. **Route** — inspect existing code and .harness/01_specs/ and .harness/01_domains/. Select only relevant files, symbols, contracts, and verification targets. Do not invent project facts.
5. **Context** — create an impact_brief.json, validate it, and assemble context using the CLI. Treat generated scan output as observations, not requirements.
6. **Implement** — make the smallest change that satisfies the approved behavior. Preserve unrelated user changes. Do not expand scope without recording the reason and obtaining approval when intent changes.
7. **Verify** — run relevant tests and checks. Compare actual behavior with every approved scenario, including negative paths and regressions. Structural CLI validation is not proof of semantic correctness.
8. **Record** — record decisions, assumptions, commands, results, failures, and remaining uncertainty in the work ledger.

## Working rules

- Ask one focused question when missing information changes business meaning, acceptance criteria, security, permissions, or causes an irreversible side effect. Do not ask about routine reversible implementation choices; choose the smallest safe option and record the assumption.
- Never fabricate requirements, test results, approvals, source references, or runtime behavior.
- Do not edit generated files under .harness/02_generated/ manually.
- Do not claim a task is verified unless the relevant checks actually ran. Distinguish passed, failed, skipped, and blocked checks.
- Keep the task's scope and exclusions visible. Avoid unrelated refactors.
- Read relevant parts of .harness/00_static/, .harness/01_specs/, and .harness/01_domains/; do not load every document by default.
- For documentation-only requests, do not modify application code.
- If the CLI is unavailable, follow the same workflow manually and state which structural checks were not run.

## CLI

Run from the target project root:

    uvx --from git+https://github.com/00700lsm/agent-rosetta.git rosetta --help
    uvx --from git+https://github.com/00700lsm/agent-rosetta.git rosetta scan
    uvx --from git+https://github.com/00700lsm/agent-rosetta.git rosetta design validate --work-id <work-id>
    uvx --from git+https://github.com/00700lsm/agent-rosetta.git rosetta design approve --work-id <work-id> --by <reviewer>
    uvx --from git+https://github.com/00700lsm/agent-rosetta.git rosetta impact validate --work-id <work-id>
    uvx --from git+https://github.com/00700lsm/agent-rosetta.git rosetta context --work-id <work-id>

Use uv run rosetta ... when developing agent-rosetta itself after uv sync --extra dev.
"""

AGENT_BLOCK = f"""{BEGIN}
## agent-rosetta

For feature work, bug fixes, refactoring, and behavior changes, read
.agents/skills/rosetta/SKILL.md and follow the project Development Rail
in .harness/00_static/rail.md.

The skill is the detailed workflow. Keep this file as the shared project
entry point; do not duplicate the full procedure here.
{END}"""

CLAUDE_BLOCK = f"""{BEGIN}
# agent-rosetta shared instructions

@AGENTS.md

For intent-preserving development workflow, load the rosetta skill from
.claude/skills/rosetta/SKILL.md when relevant.
{END}"""

GEMINI_BLOCK = f"""{BEGIN}
# agent-rosetta shared instructions

@./AGENTS.md

For intent-preserving development workflow, read
.agents/skills/rosetta/SKILL.md when relevant.
{END}"""

COPILOT_BLOCK = f"""{BEGIN}
# agent-rosetta

Follow the repository's root AGENTS.md as the shared development contract.
For feature work, bug fixes, refactoring, and behavior changes, read
.agents/skills/rosetta/SKILL.md and follow .harness/00_static/rail.md.

Preserve the user's original intent, surface material ambiguity, keep changes
within the approved scope, and report only verification that actually ran.
{END}"""

CURSOR_RULE = """---
description: Intent-preserving development workflow for this repository
alwaysApply: true
---

Follow the root AGENTS.md as the shared project instruction file.

For feature work, bug fixes, refactoring, and behavior changes, read
.agents/skills/rosetta/SKILL.md and follow .harness/00_static/rail.md.
Load detailed workflow instructions only when the task requires them.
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

def _desired(profiles: set[str]) -> tuple[dict[str, str], dict[str, str]]:
    files = {f".harness/{path}": content for path, content in HARNESS_FILES.items()}
    files[".agents/skills/rosetta/SKILL.md"] = SKILL
    if "claude" in profiles:
        files[".claude/skills/rosetta/SKILL.md"] = SKILL
    if "cursor" in profiles:
        files[".cursor/rules/rosetta.mdc"] = CURSOR_RULE
        files[".cursor/skills/rosetta/SKILL.md"] = SKILL
    if "copilot" in profiles:
        files[".github/skills/rosetta/SKILL.md"] = SKILL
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
