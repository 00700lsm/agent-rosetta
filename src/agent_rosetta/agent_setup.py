"""Install and safely update project-local coding-agent adapters for v1.0 (Rosetta Disputatio)."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from . import __version__
from .core import ROSETTA_DIR
from .templates import MANAGED_ROSETTA_FILES

REPO_SPEC = "git+https://github.com/00700lsm/agent-rosetta.git"
MANIFEST = Path(f"{ROSETTA_DIR}/agent-install.json")
BEGIN = "<!-- agent-rosetta:begin -->"
END = "<!-- agent-rosetta:end -->"
PROFILES = {"generic", "codex", "opencode", "claude", "cursor", "gemini", "copilot"}

SKILL = """---
name: rosetta
description: Run the Rosetta Disputatio 2-Layer Philosopher-Judge coding harness. Use when the user asks to implement, fix, refactor, or audit changes in this project; invoke with /rosetta start.
---

# /rosetta (Rosetta Disputatio v1.0)

This skill coordinates the **2-Layer AI Coding Harness** separating semantic judgment (Layer 1: Philosophy / Rhetoric / Common Law / Human Judge) from deterministic implementation (Layer 2: OS `mprotect` / Aquinas-First / Execution Trace).

## Commands

- `/rosetta start` — run the full 2-Layer Disputatio loop from a user request.
- `/rosetta blind` — run isolated **Blind Reverse-BDD** from `rosetta bundle-blind` only (zero prompt/verdict leakage).
- `/rosetta prosecute` — act as **Advocatus Diaboli** (7 Informal Fallacies + `.rosetta/precedents.md` audit) and emit `indictment.md` if guilty.
- `/rosetta precedent` — append a confirmed 3-line common-law ruling to `.rosetta/precedents.md`.
- `/rosetta status` — read-only snapshot of the active session, `mprotect` lock, heat alerts, and precedent count.

## Command routing

Read the argument after `/rosetta`:
- `blind`: load ONLY `references/reverse-bdd.md` and run `rosetta bundle-blind`. Never read the original prompt or `verdict.yaml`.
- `prosecute`: load `references/advocatus.md`, read `.rosetta/precedents.md`, `verdict.yaml`, `evidence.json`, and `reverse_bdd.md`, and audit for the 7 informal fallacies.
- `precedent`: record a confirmed ruling with `rosetta precedent add --fallacy ... --incident ... --principle ... [--golden-test ...]`.
- `status`: run `rosetta status` (read-only).
- `start` or no argument: run the 2-Layer loop below.

## 2-Layer Disputatio Loop (`/rosetta start`)

1. **Layer 1 — Enthymeme Unpacker & 5-Line Verdict (`references/judgment.md`)**
   - Before writing any code, confess **3 hidden premises** omitted from the user's request with crisp options.
   - Wait for the **Human Judge** to confirm the premises.
   - Write a concise `.rosetta/sessions/<session_id>/verdict.yaml` (premises, 3-5 line `causal_chain` with `perm: W` / `perm: R (call required)`, and `keep_invariants`).
2. **Layer 2 — Deterministic Implementation (`references/implementation.md`)**
   - Activate `mprotect` lock: `rosetta lock .rosetta/sessions/<session_id>/verdict.yaml`.
   - Follow **Aquinas-First Protocol**: before writing a single line of code, state **3 Objections** (strongest counterexamples/edge cases) and **Rebuttal** (failure & compensation rules).
   - Implement strictly within `perm: W` symbols (and new files).
   - Run `rosetta check`. On `SEGFAULT` (`PROT_READ` violation), stop immediately—do not bypass or edit outside scope; escalate a `PAGE FAULT` report to the Human Judge for `W` expansion.
   - Run `rosetta trace <pytest_target>` to execute tests, collect static/dynamic call traces, and emit `evidence.json`.
3. **Layer 1 — Blind Reverse-BDD (`references/reverse-bdd.md`)**
   - Run `rosetta bundle-blind` and pass ONLY that isolated output to a clean blind audit (subagent or fresh context without the user prompt or `verdict.yaml`). Save 3-5 lines of Given-When-Then to `reverse_bdd.md`.
4. **Layer 1 — Advocatus Diaboli (`references/advocatus.md`)**
   - Audit diff, tests, trace, `reverse_bdd.md`, and `.rosetta/precedents.md` against the **7 Informal Fallacies** (mandatory when `heat.json` flags a hot symbol).
   - If any count is found, write `indictment.md` and either fix the code or present a formal rebuttal to the Human Judge.
5. **Human Judge Ruling & Common-Law Memory**
   - Present `reverse_bdd.md` (5-second semantic check), `indictment.md` (if any), and test/trace status to the Human Judge.
   - Never auto-approve or auto-merge. When a ruling establishes a durable rule or confirms a fallacy, record a 3-line precedent via `rosetta precedent add`.

## Non-goals (Anti-overfitting guardrails)

- **No upfront codification**: Do NOT write bulky upfront specification libraries or ontology graphs before coding. Start with an empty `.rosetta/precedents.md`.
- **No automated verdict**: Neither Blind Reverse-BDD nor Advocatus Diaboli may auto-approve or auto-merge. Final judgment always belongs to the Human Judge.
- **No prompt bloat**: Keep `verdict.yaml` around 5-10 lines and each precedent in `precedents.md` strictly to 3 lines.

## CLI boundary

The CLI handles deterministic locking, AST/diff enforcement, tracing, blind bundling, precedent appending, and heat tracking. It never calls LLM APIs directly.

Resolve the CLI binary in this priority order (prefer project-local execution without network calls):
1. Project-local isolated CLI: `.rosetta/.venv/bin/rosetta <command>` (Windows: `.rosetta/.venv/Scripts/rosetta.exe`)
2. Active repo development checkout (only when developing agent-rosetta itself): `uv run rosetta <command>`
3. Local PATH binary (if installed): `rosetta <command>`
4. Offline uv cache fallback: `uvx --offline --from git+https://github.com/00700lsm/agent-rosetta.git rosetta <command>`
5. Last resort (only if local cache is empty): `uvx --from git+https://github.com/00700lsm/agent-rosetta.git rosetta <command>`
"""

AGENT_BLOCK = f"""{BEGIN}
## agent-rosetta (Rosetta Disputatio v1.0)

For feature work, bug fixes, refactoring, and behavior changes, invoke
`/rosetta start` and follow `.agents/skills/rosetta/SKILL.md`.

Never write code before confirming hidden premises and locking a 5-line
`verdict.yaml`. Respect `PROT_READ` boundaries enforced by `rosetta check`,
and leave final semantic judgment to the Human Judge.
{END}"""

CLAUDE_BLOCK = f"""{BEGIN}
# agent-rosetta shared instructions

@AGENTS.md

For feature work, invoke `/rosetta start` using
`.claude/skills/rosetta/SKILL.md`.
{END}"""

GEMINI_BLOCK = f"""{BEGIN}
# agent-rosetta shared instructions

@./AGENTS.md

For feature work, invoke `/rosetta start` using
`.agents/skills/rosetta/SKILL.md`.
{END}"""

COPILOT_BLOCK = f"""{BEGIN}
# agent-rosetta

Follow the repository's root `AGENTS.md` as the shared development contract.
For feature work, bug fixes, refactoring, and behavior changes, invoke
`/rosetta start` and follow `.agents/skills/rosetta/SKILL.md`.

Unpack hidden premises before coding, stay within `perm: W` symbol locks,
and verify behavior via Blind Reverse-BDD and Advocatus Diaboli.
{END}"""

CURSOR_RULE = """---
description: Rosetta Disputatio 2-Layer Philosopher-Judge coding harness
alwaysApply: true
---

Follow the root `AGENTS.md` as the shared project instruction file.

For feature work, bug fixes, refactoring, and behavior changes, invoke
`/rosetta start` and follow `.agents/skills/rosetta/SKILL.md`.
Unpack hidden premises first, obey `mprotect` `W/R` locks, and leave final
judgment to the Human Judge.
"""

REFERENCE_FILES: dict[str, str] = {
    "judgment.md": """# Layer 1 — Judgment: Enthymeme Unpacker & 5-Line Verdict

## 1. Enthymeme Unpacker (Before any code)

Natural-language requests are enthymemes with omitted premises (e.g., "add order cancellation").
Do NOT guess missing premises or overthink silently. Before writing code:

1. Confess **3 Hidden Premises** missing from the request (state eligibility, failure/rollback rules, downstream side effects, or permission scope).
2. Present crisp options for each premise (2-3 concrete choices per premise).
3. **Stop and wait** until the Human Judge selects or confirms the premises.

## 2. Causal Action-Function Chain (`verdict.yaml`)

Once premises are confirmed, write `.rosetta/sessions/<session_id>/verdict.yaml` (keep concise, ~5-10 lines):

```yaml
task: "One-line task summary"
premises:
  - "Confirmed premise 1"
  - "Confirmed premise 2"
causal_chain:
  - step: "When trigger"    | symbol: "pkg.module.target_fn"  | perm: "W"
  - step: "And side effect" | symbol: "pkg.other.downstream"  | perm: "R (call required)"
  - step: "Then outcome"    | symbol: "pkg.third.finalize"    | perm: "R (call required)"
keep_invariants:
  - "Existing invariant or symbol that must never change"
```

Rules:
- `perm: W` opens a symbol for `PROT_WRITE` in Layer 2 `mprotect`. Every other existing symbol in the repository remains `PROT_READ`.
- `perm: R (call required)` forbids modifying that symbol while requiring Layer 2 trace verification that the call actually occurs.
- Keep `verdict.yaml` short. Never write upfront multi-page specifications.
""",
    "implementation.md": """# Layer 2 — Implementation: mprotect, Aquinas-First & Trace

## 1. Lock the session (`rosetta lock`)

Run:
```bash
.rosetta/.venv/bin/rosetta lock .rosetta/sessions/<session_id>/verdict.yaml
```
Inspect any `heat_alerts`: if a symbol exceeds the failure heat threshold, keep edits minimal and treat Advocatus Diaboli audit as **mandatory**.

## 2. Aquinas-First Protocol (Order of generation)

Before writing a single line of implementation code, output two brief blocks first so attention passes through counterexamples before code generation:

1. **Objections (3 strongest counterexamples)**: Three concrete edge cases, invalid states, or failure paths that could break this implementation.
2. **Rebuttal (failure & compensation conditions)**: Exact guard conditions, error handling, and rollback/compensation rules that prevent those failures.

## 3. Implement within `PROT_WRITE` boundaries

- Edit ONLY symbols marked `perm: W` (and newly created files).
- Add invariant assertions where appropriate (e.g., `assert stock >= 0`).
- Write honest tests that exercise the real causal chain instead of mocking away required downstream calls.

## 4. Hard Gates (`rosetta check` & `rosetta trace`)

1. Enforce symbol boundaries:
   ```bash
   .rosetta/.venv/bin/rosetta check
   ```
   - If `SEGFAULT` (`PAGE FAULT`) is reported, **STOP**. Do not silently edit outside `perm: W`. Escalate a `PAGE FAULT` report to the Human Judge requesting `W` permission expansion on `verdict.yaml`, then re-run `rosetta lock`.
2. Run tests and capture static + dynamic execution traces:
   ```bash
   .rosetta/.venv/bin/rosetta trace <pytest_target>
   ```
   - Must exit `0` (all tests pass) and write `.rosetta/sessions/<session_id>/evidence.json`.
   - Check `missing_required_calls` in `evidence.json` before handing off to Layer 1.
""",
    "reverse-bdd.md": """# Layer 1 — Blind Reverse-BDD (Isolated Back-Translation)

## Strict Isolation Principle

- **DO NOT READ** the user's original prompt, chat requirements, `verdict.yaml`, or `premises`.
- Input ONLY the isolated output of:
  ```bash
  .rosetta/.venv/bin/rosetta bundle-blind
  ```
- Prefer delegating this step to a fresh subagent/context that receives ONLY the `bundle-blind` text and this fixed instruction.

## Output Format (3-5 lines, save to `reverse_bdd.md`)

Translate the observed `[git diff + static calls + dynamic trace + test summary]` back into plain Given-When-Then behavior:

```markdown
# Blind Reverse-BDD (I')

- **Given** <actual preconditions enforced in code>
- **When** <triggering function/event>
- **Then** <actual state changes and downstream calls observed in trace>
- **Missing / Risk**: <unhandled failure paths, missing rollbacks, or unexpected side effects observed in diff>
```

Keep this prompt fixed and project-independent to maximize prompt-cache reuse.
""",
    "advocatus.md": """# Layer 1 — Advocatus Diaboli (7 Informal Fallacies & Precedent Audit)

Adopt the role of a strict **Prosecutor**, not a polite reviewer.
Inspect `verdict.yaml`, `evidence.json` (diff + static/dynamic trace + `missing_required_calls`), `reverse_bdd.md`, and `.rosetta/precedents.md`.

## The 7 Informal Fallacies

Check every submission against all 7 counts:

1. **선결문제 요구 (Begging the Question / Circularity)**: Tests mirror the freshly written implementation or mock everything so they only prove "my code did what I typed", not the requirement.
2. **애매어의 오류 (Equivocation)**: User terms ("cancel", "delete", "discount") subtly shift meaning in code while reusing the same name.
3. **허수아비 공격 (Strawman)**: Hard real-world conditions were silently replaced with an easier condition and reported as complete.
4. **논점 일탈 (Red Herring)**: Unrelated refactors, renames, or noisy logging dilute or obscure the core change.
5. **성급한 일반화 (Hasty Generalization)**: Unjustified abstract base classes, factories, or config layers added where a simple branch suffices.
6. **침묵으로부터의 논증 (Argument from Silence)**: Assuming failure will never occur because the user did not spell out error/rollback paths.
7. **비약의 오류 (Non Sequitur)**: Broken causal chain (e.g., required downstream call missing in trace) or integration mocked out while claiming end-to-end behavior is verified.

## Precedent & Verdict Procedure

1. Check `.rosetta/precedents.md` for any violated prior rulings.
2. If **>= 1 count** or precedent violation is found:
   - Write `.rosetta/sessions/<session_id>/indictment.md` citing the exact fallacy, code/trace evidence, and violated precedent (if any).
   - Record failure heat if confirmed: `rosetta heat bump --symbol <sym> --kind indictment`.
   - Require the implementer to either fix the code and re-run Layer 2 gates, or submit a rebuttal to the Human Judge.
3. If **0 counts** are found: report `NO INDICTMENT` with brief evidence, and hand off `reverse_bdd.md` + `evidence.json` to the **Human Judge** for final ruling.
4. After the Human Judge confirms a guilty ruling or declares a permanent principle, record a 3-line precedent:
   ```bash
   .rosetta/.venv/bin/rosetta precedent add \\
     --fallacy "애매어의 오류" --fallacy "비약의 오류" \\
     --incident "<what happened>" \\
     --principle "<confirmed rule>" \\
     --golden-test "tests/golden/test_precedent_001.py"
   ```
""",
}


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
    if (
        not isinstance(data, dict)
        or data.get("schema_version") != 1
        or not isinstance(data.get("files"), dict)
        or not isinstance(data.get("blocks"), dict)
        or not isinstance(data.get("profiles", []), list)
    ):
        raise ValueError(f"Invalid {MANIFEST.as_posix()} format")
    for mapping in (data["files"], data["blocks"]):
        for key, value in mapping.items():
            if (
                not isinstance(key, str)
                or not isinstance(value, str)
                or len(value) != 64
                or any(c not in "0123456789abcdef" for c in value)
            ):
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
    return content[start : end + len(END)]


def _merge_block(existing: str, block: str) -> str:
    current = _extract_block(existing)
    if current is None:
        separator = "" if not existing or existing.endswith("\n") else "\n"
        return existing + separator + "\n" + block + "\n"
    return existing.replace(current, block, 1)


def _skill_tree() -> dict[str, str]:
    return {
        ".agents/skills/rosetta/SKILL.md": SKILL,
        **{f".agents/skills/rosetta/references/{name}": content for name, content in REFERENCE_FILES.items()},
    }


def _desired(profiles: set[str]) -> tuple[dict[str, str], dict[str, str]]:
    files = {f"{ROSETTA_DIR}/{path}": content for path, content in MANAGED_ROSETTA_FILES.items()}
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
    if not (root / ROSETTA_DIR).is_dir():
        raise ValueError(f"agent-rosetta is not initialized in this project ({ROSETTA_DIR}/ missing); run rosetta init first")
    state = _load_manifest(root)
    selected = profiles if profiles is not None else state.get("profiles") or "all"
    return install_agents(root, selected, dry_run=dry_run)


def _local_cli_paths(root: Path) -> tuple[Path, Path, Path]:
    venv_dir = _safe_target(root, f"{ROSETTA_DIR}/.venv")
    if os.name == "nt":
        return venv_dir, venv_dir / "Scripts" / "python.exe", venv_dir / "Scripts" / "rosetta.exe"
    return venv_dir, venv_dir / "bin" / "python", venv_dir / "bin" / "rosetta"


def _default_cli_source() -> str:
    candidate = Path(__file__).resolve().parents[2]
    if (candidate / "pyproject.toml").is_file() and (candidate / "src" / "agent_rosetta").is_dir():
        return str(candidate)
    return REPO_SPEC


def install_local_cli(root: Path, *, source: str | None = None, dry_run: bool = False) -> dict[str, Any]:
    """Install or update the project-isolated CLI under .rosetta/.venv."""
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
            "reason": f"uv not found on PATH; skipped {ROSETTA_DIR}/.venv setup",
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
                "reason": (created.stderr or created.stdout).strip() or f"failed to create {ROSETTA_DIR}/.venv",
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
