"""Layer 2: OS mprotect-style R/W symbol lock (`rosetta lock` / `rosetta check`)."""
from __future__ import annotations

import ast
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .core import (
    current_git_sha,
    read_json,
    resolve_session_id,
    rosetta_dir,
    session_dir,
    set_active_session,
    slugify_session_id,
    utc_now,
    write_json,
)
from .heat import bump_heat, hot_symbols
from .verdict import load_verdict

LOCK_FILE = "lock.json"
VERDICT_FILE = "verdict.yaml"
HUNK_RE = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
IGNORED_PREFIXES = (".rosetta/", ".agents/", ".claude/", ".cursor/", ".github/skills/")


@dataclass(frozen=True)
class SymbolSpan:
    name: str
    start_line: int
    end_line: int
    kind: str  # "function", "async_function", "class", "import"


def _module_names(rel_path: str) -> list[str]:
    path = Path(rel_path)
    if path.suffix != ".py":
        return []
    parts = list(path.with_suffix("").parts)
    if parts and parts[-1] == "__init__":
        parts = parts[:-1]
    if not parts:
        return []
    names = [".".join(parts)]
    if len(parts) > 1 and parts[0] == "src":
        names.append(".".join(parts[1:]))
    return names


def _extract_spans(source: str) -> list[SymbolSpan]:
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return []
    spans: list[SymbolSpan] = []

    def _visit(node: ast.AST, scope: list[str]) -> None:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.Import, ast.ImportFrom)):
                start = getattr(child, "lineno", 0)
                end = getattr(child, "end_lineno", start)
                if start and not scope:
                    spans.append(SymbolSpan(name="<import>", start_line=start, end_line=end, kind="import"))
            elif isinstance(child, ast.ClassDef):
                name = ".".join(scope + [child.name])
                start = min([child.lineno] + [d.lineno for d in child.decorator_list])
                end = getattr(child, "end_lineno", child.lineno)
                spans.append(SymbolSpan(name=name, start_line=start, end_line=end, kind="class"))
                _visit(child, scope + [child.name])
            elif isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                name = ".".join(scope + [child.name])
                start = min([child.lineno] + [d.lineno for d in child.decorator_list])
                end = getattr(child, "end_lineno", child.lineno)
                kind = "async_function" if isinstance(child, ast.AsyncFunctionDef) else "function"
                spans.append(SymbolSpan(name=name, start_line=start, end_line=end, kind=kind))
                _visit(child, scope + [child.name])

    _visit(tree, [])
    return spans


def _symbol_at_line(spans: list[SymbolSpan], line: int) -> SymbolSpan | None:
    containing = [span for span in spans if span.start_line <= line <= span.end_line]
    if not containing:
        return None
    # Pick innermost span (smallest line range; prefer function over enclosing class).
    return min(containing, key=lambda s: (s.end_line - s.start_line, 0 if s.kind != "class" else 1))


def _is_test_path(rel_path: str) -> bool:
    parts = Path(rel_path).parts
    name = Path(rel_path).name
    return (parts and parts[0] in {"tests", "test"}) or name.startswith("test_") or name.endswith("_test.py")


def _file_has_writable_symbol(rel_path: str, writable: list[str]) -> bool:
    modules = _module_names(rel_path)
    for target in writable:
        if target == rel_path or target.rstrip("/") == rel_path:
            return True
        for mod in modules:
            if target == mod or target.startswith(mod + "."):
                return True
    return False


def _symbol_is_writable(sym_name: str, rel_path: str, writable: list[str]) -> bool:
    modules = _module_names(rel_path)
    if sym_name == "<import>":
        return _file_has_writable_symbol(rel_path, writable)
    candidates = {sym_name}
    for mod in modules:
        candidates.add(f"{mod}.{sym_name}")
    for target in writable:
        if target == rel_path:
            return True
        if target in modules:
            return True
        if target in candidates:
            return True
        for cand in candidates:
            if cand.startswith(target + "."):
                return True
    return False


def _canonical_symbol(sym_name: str, rel_path: str) -> str:
    modules = _module_names(rel_path)
    preferred_mod = modules[-1] if modules else rel_path
    if sym_name in {"<module>", "<import>"}:
        return f"{preferred_mod}:{sym_name}"
    return f"{preferred_mod}.{sym_name}"


def lock_session(
    root: Path,
    verdict_path: Path,
    *,
    session_id: str | None = None,
) -> dict[str, Any]:
    verdict_file = verdict_path if verdict_path.is_absolute() else (root / verdict_path)
    verdict = load_verdict(verdict_file)

    resolved_id = session_id
    if not resolved_id:
        sessions_root = (rosetta_dir(root) / "sessions").resolve()
        try:
            rel = verdict_file.resolve().relative_to(sessions_root)
            if len(rel.parts) >= 2:
                resolved_id = rel.parts[0]
        except ValueError:
            pass
    if not resolved_id:
        resolved_id = slugify_session_id(verdict.task)

    sdir = session_dir(root, resolved_id)
    sdir.mkdir(parents=True, exist_ok=True)
    target_verdict = sdir / VERDICT_FILE
    if verdict_file.resolve() != target_verdict.resolve():
        shutil.copyfile(verdict_file, target_verdict)

    all_symbols = list(dict.fromkeys(verdict.writable_symbols + verdict.readable_symbols))
    alerts = hot_symbols(root, all_symbols)
    lock_data = {
        "schema_version": "1.0",
        "session_id": resolved_id,
        "locked_at": utc_now(),
        "base_sha": current_git_sha(root),
        "verdict_path": target_verdict.relative_to(root).as_posix(),
        "task": verdict.task,
        "writable_symbols": verdict.writable_symbols,
        "readable_symbols": verdict.readable_symbols,
        "required_calls": verdict.required_calls,
        "heat_alerts": alerts,
        "mandatory_advocatus": bool(alerts),
    }
    write_json(sdir / LOCK_FILE, lock_data)
    set_active_session(root, resolved_id)
    return {"lock": lock_data, "warnings": verdict.warnings}


def _git_show_file(root: Path, ref: str, rel_path: str) -> str | None:
    proc = subprocess.run(
        ["git", "-C", str(root), "show", f"{ref}:{rel_path}"],
        capture_output=True,
        text=True,
    )
    return proc.stdout if proc.returncode == 0 else None


def _parse_unified_diff(diff_text: str) -> list[dict[str, Any]]:
    files: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None
    for line in diff_text.splitlines():
        if line.startswith("diff --git "):
            if current is not None:
                files.append(current)
            current = {"old_path": None, "new_path": None, "is_new": False, "is_deleted": False, "hunks": []}
            continue
        if current is None:
            continue
        if line.startswith("--- "):
            raw = line[4:].strip()
            if raw == "/dev/null":
                current["is_new"] = True
            elif raw.startswith("a/"):
                current["old_path"] = raw[2:]
            else:
                current["old_path"] = raw
        elif line.startswith("+++ "):
            raw = line[4:].strip()
            if raw == "/dev/null":
                current["is_deleted"] = True
            elif raw.startswith("b/"):
                current["new_path"] = raw[2:]
            else:
                current["new_path"] = raw
        elif line.startswith("@@ "):
            match = HUNK_RE.match(line)
            if match:
                old_start = int(match.group(1))
                old_count = int(match.group(2)) if match.group(2) is not None else 1
                new_start = int(match.group(3))
                new_count = int(match.group(4)) if match.group(4) is not None else 1
                current["hunks"].append((old_start, old_count, new_start, new_count))
    if current is not None:
        files.append(current)
    return files


def _git_diff_text(root: Path, base_ref: str | None) -> tuple[str, str]:
    ref = base_ref or "HEAD"
    proc = subprocess.run(
        ["git", "-C", str(root), "diff", "--no-color", "-U0", ref],
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        raise ValueError(f"git diff against {ref} failed: {(proc.stderr or proc.stdout).strip()}")
    return proc.stdout, ref


def check_lock(
    root: Path,
    *,
    session_id: str | None = None,
    base_ref: str | None = None,
    allow_tests: bool = False,
    record_heat: bool = True,
) -> dict[str, Any]:
    sid = resolve_session_id(root, session_id)
    sdir = session_dir(root, sid)
    lock_data = read_json(sdir / LOCK_FILE)
    writable: list[str] = list(lock_data.get("writable_symbols", []))

    ref_to_use = base_ref or lock_data.get("base_sha") or "HEAD"
    diff_text, resolved_ref = _git_diff_text(root, ref_to_use)
    parsed_files = _parse_unified_diff(diff_text)

    violations: list[dict[str, Any]] = []
    checked_symbols: set[str] = set()

    for entry in parsed_files:
        rel_path = entry["new_path"] or entry["old_path"]
        if not rel_path:
            continue
        if any(rel_path.startswith(prefix) for prefix in IGNORED_PREFIXES):
            continue
        # Section 4.1: new files are PROT_WRITE by default.
        if entry["is_new"]:
            continue
        if allow_tests and _is_test_path(rel_path):
            continue

        if entry["is_deleted"]:
            if not _file_has_writable_symbol(rel_path, writable):
                violations.append({
                    "file": rel_path,
                    "symbol": rel_path,
                    "lines": "deleted",
                    "reason": "Deleted PROT_READ file outside writable scope",
                })
            continue

        if not rel_path.endswith(".py"):
            if rel_path not in writable:
                violations.append({
                    "file": rel_path,
                    "symbol": rel_path,
                    "lines": "modified",
                    "reason": "Modified PROT_READ non-Python file outside writable scope",
                })
            continue

        old_source = _git_show_file(root, resolved_ref, entry["old_path"] or rel_path) or ""
        disk_path = root / rel_path
        new_source = disk_path.read_text(encoding="utf-8") if disk_path.is_file() else ""
        old_lines = old_source.splitlines()
        new_lines = new_source.splitlines()
        old_spans = _extract_spans(old_source)
        new_spans = _extract_spans(new_source)

        seen_in_file: dict[str, list[int]] = {}
        for old_start, old_count, new_start, new_count in entry["hunks"]:
            if old_count > 0:
                for lineno in range(old_start, old_start + old_count):
                    span = _symbol_at_line(old_spans, lineno)
                    if span is None and 1 <= lineno <= len(old_lines) and not old_lines[lineno - 1].strip():
                        continue
                    sym = span.name if span else "<module>"
                    seen_in_file.setdefault(sym, []).append(lineno)
            if new_count > 0:
                for lineno in range(new_start, new_start + new_count):
                    span = _symbol_at_line(new_spans, lineno)
                    if span is None and 1 <= lineno <= len(new_lines) and not new_lines[lineno - 1].strip():
                        continue
                    sym = span.name if span else "<module>"
                    seen_in_file.setdefault(sym, []).append(lineno)

        for sym_name, lines in sorted(seen_in_file.items()):
            canonical = _canonical_symbol(sym_name, rel_path)
            checked_symbols.add(canonical)
            if not _symbol_is_writable(sym_name, rel_path, writable):
                line_summary = f"L{min(lines)}-L{max(lines)}" if min(lines) != max(lines) else f"L{min(lines)}"
                violations.append({
                    "file": rel_path,
                    "symbol": canonical,
                    "lines": line_summary,
                    "reason": "PROT_READ symbol modified outside perm: W",
                })

    if violations and record_heat:
        for item in violations:
            bump_heat(root, item["symbol"], "segfault")

    return {
        "ok": not violations,
        "session_id": sid,
        "base_ref": resolved_ref,
        "writable_symbols": writable,
        "checked_symbols": sorted(checked_symbols),
        "violations": violations,
        "heat_alerts": hot_symbols(root, writable),
    }
