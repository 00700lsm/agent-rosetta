"""Layer 2: Deterministic trace, static call extraction, hard gate & blind bundle."""
from __future__ import annotations

import ast
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

from .core import (
    current_git_sha,
    read_json,
    resolve_session_id,
    session_dir,
    utc_now,
    write_json,
)
from .heat import bump_heat, decay_heat
from .mprotect import LOCK_FILE, _is_test_path, _module_names

EVIDENCE_FILE = "evidence.json"

BLIND_REVERSE_BDD_HEADER = """# Blind Reverse-BDD Audit Input (Isolated)

Rules:
- You are NOT given the original user prompt or judgment verdict.
- Inspect ONLY the git diff, static/dynamic call sequences, and test summary below.
- Report in 3-5 lines of Given-When-Then:
  1. What the code actually does (observable behavior and state changes).
  2. Which downstream functions are actually invoked in sequence.
  3. Any missing edge cases, error/rollback paths, or unintended side effects.
"""

_TRACE_RUNNER = r"""
import json
import os
import sys
from pathlib import Path

root = Path(os.environ["ROSETTA_TRACE_ROOT"]).resolve()
output_path = Path(os.environ["ROSETTA_TRACE_OUT"])
target = os.environ["ROSETTA_TRACE_TARGET"]
pkg_filter = [p for p in os.environ.get("ROSETTA_TRACE_PACKAGES", "").split(",") if p]

if str(root) not in sys.path:
    sys.path.insert(0, str(root))
src_dir = root / "src"
if src_dir.is_dir() and str(src_dir) not in sys.path:
    sys.path.insert(0, str(src_dir))

import pytest

EXCLUDED_PARTS = {".venv", ".rosetta", ".git", "__pycache__", "site-packages"}


def _qualname(frame):
    code = frame.f_code
    filename = code.co_filename
    if not filename or filename.startswith("<"):
        return None
    try:
        resolved = Path(filename).resolve()
        rel = resolved.relative_to(root)
    except (OSError, ValueError):
        return None
    if any(part in EXCLUDED_PARTS for part in rel.parts):
        return None
    if rel.parts and rel.parts[0] in {"tests", "test"}:
        return None
    if rel.name.startswith("test_") or rel.name.endswith("_test.py"):
        return None
    if code.co_name in {"<module>", "<listcomp>", "<dictcomp>", "<setcomp>", "<genexpr>"}:
        return None
    parts = list(rel.with_suffix("").parts)
    if parts and parts[0] == "src" and len(parts) > 1:
        parts = parts[1:]
    if parts and parts[-1] == "__init__":
        parts = parts[:-1]
    mod = ".".join(parts)
    if pkg_filter and not any(mod == pkg or mod.startswith(pkg + ".") for pkg in pkg_filter):
        return None
    cls_name = None
    if "self" in frame.f_locals:
        cls_name = type(frame.f_locals["self"]).__name__
    elif "cls" in frame.f_locals and isinstance(frame.f_locals["cls"], type):
        cls_name = frame.f_locals["cls"].__name__
    if cls_name:
        return f"{mod}.{cls_name}.{code.co_name}" if mod else f"{cls_name}.{code.co_name}"
    return f"{mod}.{code.co_name}" if mod else code.co_name


class _TracePlugin:
    def __init__(self):
        self.traces = []

    @pytest.hookimpl(hookwrapper=True)
    def pytest_runtest_call(self, item):
        calls = []
        edges = []
        edge_set = set()
        stack = []

        def _tracer(frame, event, arg):
            if event == "call":
                sym = _qualname(frame)
                if sym:
                    if stack:
                        edge = f"{stack[-1]} -> {sym}"
                        if edge not in edge_set and len(edges) < 200:
                            edge_set.add(edge)
                            edges.append(edge)
                    if (not calls or calls[-1] != sym) and len(calls) < 200:
                        calls.append(sym)
                    stack.append(sym)
                return _tracer
            if event == "return":
                sym = _qualname(frame)
                if sym and stack and stack[-1] == sym:
                    stack.pop()
            return _tracer

        sys.settrace(_tracer)
        try:
            yield
        finally:
            sys.settrace(None)
            self.traces.append({"test": item.nodeid, "calls": calls, "edges": edges})


plugin = _TracePlugin()
exit_code = pytest.main([target, "-q"], plugins=[plugin])
output_path.write_text(json.dumps({"exit_code": int(exit_code), "traces": plugin.traces}, ensure_ascii=False), encoding="utf-8")
sys.exit(int(exit_code))
"""


def _dotted(node: ast.AST) -> str | None:
    parts: list[str] = []
    current = node
    while isinstance(current, ast.Attribute):
        parts.append(current.attr)
        current = current.value
    if isinstance(current, ast.Name):
        parts.append(current.id)
        return ".".join(reversed(parts))
    return None


def extract_static_calls(root: Path, rel_paths: list[str]) -> dict[str, list[str]]:
    result: dict[str, list[str]] = {}
    for rel_path in sorted(set(rel_paths)):
        if not rel_path.endswith(".py") or _is_test_path(rel_path):
            continue
        disk_path = root / rel_path
        if not disk_path.is_file():
            continue
        try:
            tree = ast.parse(disk_path.read_text(encoding="utf-8"), filename=rel_path)
        except (OSError, UnicodeDecodeError, SyntaxError):
            continue
        modules = _module_names(rel_path)
        mod = modules[-1] if modules else rel_path

        def _visit(node: ast.AST, scope: list[str]) -> None:
            for child in ast.iter_child_nodes(node):
                if isinstance(child, ast.ClassDef):
                    _visit(child, scope + [child.name])
                elif isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    qual = ".".join([mod, *scope, child.name])
                    called: set[str] = set()
                    for sub in ast.walk(child):
                        if isinstance(sub, ast.Call):
                            expr = _dotted(sub.func)
                            if expr:
                                called.add(expr)
                    result[qual] = sorted(called)
                    _visit(child, scope + [child.name])

        _visit(tree, [])
    return result


def _changed_files_and_diff(root: Path, base_ref: str | None) -> tuple[list[str], str]:
    ref = base_ref or "HEAD"
    diff_proc = subprocess.run(
        ["git", "-C", str(root), "diff", "--no-color", ref, "--", ".", ":(exclude).rosetta"],
        capture_output=True,
        text=True,
    )
    diff_text = diff_proc.stdout if diff_proc.returncode == 0 else ""

    names_proc = subprocess.run(
        ["git", "-C", str(root), "diff", "--name-only", ref, "--", ".", ":(exclude).rosetta"],
        capture_output=True,
        text=True,
    )
    changed = [line.strip() for line in names_proc.stdout.splitlines() if line.strip()] if names_proc.returncode == 0 else []

    untracked_proc = subprocess.run(
        ["git", "-C", str(root), "ls-files", "--others", "--exclude-standard", "--", ".", ":(exclude).rosetta"],
        capture_output=True,
        text=True,
    )
    untracked = (
        [line.strip() for line in untracked_proc.stdout.splitlines() if line.strip()]
        if untracked_proc.returncode == 0
        else []
    )
    extra_diffs: list[str] = []
    for rel in untracked:
        changed.append(rel)
        path = root / rel
        if path.is_file() and rel.endswith(".py"):
            try:
                content = path.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue
            added_lines = "\n".join(f"+{line}" for line in content.splitlines())
            extra_diffs.append(f"diff --git a/{rel} b/{rel}\n--- /dev/null\n+++ b/{rel}\n{added_lines}\n")

    full_diff = diff_text + ("\n" if diff_text and extra_diffs and not diff_text.endswith("\n") else "") + "".join(extra_diffs)
    return sorted(set(changed)), full_diff


def _call_observed(required_symbol: str, dynamic_traces: list[dict[str, Any]], static_calls: dict[str, list[str]]) -> bool:
    short_name = required_symbol.split(".")[-1]
    for trace in dynamic_traces:
        for call in trace.get("calls", []):
            if call == required_symbol or call.endswith("." + required_symbol) or call.endswith("." + short_name):
                return True
    for called_list in static_calls.values():
        for expr in called_list:
            if expr == required_symbol or expr == short_name or expr.endswith("." + short_name):
                return True
    return False


def _select_python(root: Path) -> str:
    for candidate in (
        root / ".venv" / "bin" / "python",
        root / ".venv" / "Scripts" / "python.exe",
    ):
        if candidate.is_file():
            return str(candidate)
    return sys.executable


def run_trace(
    root: Path,
    pytest_target: str,
    *,
    session_id: str | None = None,
    packages: list[str] | None = None,
    python_executable: str | None = None,
) -> dict[str, Any]:
    sid = resolve_session_id(root, session_id)
    sdir = session_dir(root, sid)
    lock_file = sdir / LOCK_FILE
    lock_data = read_json(lock_file) if lock_file.is_file() else {}
    base_ref = lock_data.get("base_sha")

    py_bin = python_executable or _select_python(root)
    with tempfile.NamedTemporaryFile(prefix="rosetta-trace-", suffix=".json", delete=False) as tmp:
        out_path = Path(tmp.name)

    env = dict(os.environ)
    env["ROSETTA_TRACE_ROOT"] = str(root)
    env["ROSETTA_TRACE_OUT"] = str(out_path)
    env["ROSETTA_TRACE_TARGET"] = pytest_target
    env["ROSETTA_TRACE_PACKAGES"] = ",".join(packages or [])

    try:
        proc = subprocess.run(
            [py_bin, "-c", _TRACE_RUNNER],
            cwd=str(root),
            env=env,
            capture_output=True,
            text=True,
        )
        trace_payload = {"exit_code": proc.returncode, "traces": []}
        if out_path.is_file() and out_path.stat().st_size > 0:
            trace_payload = json.loads(out_path.read_text(encoding="utf-8"))
    finally:
        if out_path.exists():
            out_path.unlink()

    changed_files, diff_text = _changed_files_and_diff(root, base_ref)
    static_calls = extract_static_calls(root, changed_files)
    dynamic_traces = trace_payload.get("traces", [])
    exit_code = int(trace_payload.get("exit_code", proc.returncode))

    required_calls: list[str] = list(lock_data.get("required_calls", []))
    missing_required = [
        sym for sym in required_calls if not _call_observed(sym, dynamic_traces, static_calls)
    ]

    writable_symbols: list[str] = list(lock_data.get("writable_symbols", []))
    if exit_code != 0:
        for sym in writable_symbols:
            bump_heat(root, sym, "test_fail")
    elif writable_symbols:
        decay_heat(root, writable_symbols)

    evidence = {
        "schema_version": "1.0",
        "session_id": sid,
        "timestamp": utc_now(),
        "git_sha": current_git_sha(root),
        "pytest_target": pytest_target,
        "pytest_exit_code": exit_code,
        "pytest_output": (proc.stdout + ("\n" + proc.stderr if proc.stderr else "")).strip(),
        "changed_files": changed_files,
        "git_diff": diff_text,
        "static_calls": static_calls,
        "dynamic_traces": dynamic_traces,
        "missing_required_calls": missing_required,
    }
    write_json(sdir / EVIDENCE_FILE, evidence)
    return evidence


def build_blind_bundle(root: Path, *, session_id: str | None = None) -> str:
    """Build strictly isolated input for Blind Reverse-BDD (zero verdict/prompt leakage)."""
    sid = resolve_session_id(root, session_id)
    evidence = read_json(session_dir(root, sid) / EVIDENCE_FILE)

    sections: list[str] = [BLIND_REVERSE_BDD_HEADER.rstrip()]

    diff_text = (evidence.get("git_diff") or "").strip()
    sections.append("===== MINIMAL GIT DIFF =====\n" + (diff_text or "(no diff recorded)"))

    static_calls = evidence.get("static_calls") or {}
    if static_calls:
        static_lines = [f"- {fn}: {', '.join(calls) if calls else '(no calls)'}" for fn, calls in sorted(static_calls.items())]
        sections.append("===== STATIC CALLS (MODIFIED SYMBOLS) =====\n" + "\n".join(static_lines))
    else:
        sections.append("===== STATIC CALLS (MODIFIED SYMBOLS) =====\n(none)")

    dynamic_traces = evidence.get("dynamic_traces") or []
    trace_lines: list[str] = []
    for item in dynamic_traces:
        test_name = item.get("test", "(unknown test)")
        edges = item.get("edges") or []
        calls = item.get("calls") or []
        trace_lines.append(f"[{test_name}]")
        if edges:
            trace_lines.append("  edges: " + " | ".join(edges))
        elif calls:
            trace_lines.append("  calls: " + " -> ".join(calls))
        else:
            trace_lines.append("  (no domain calls traced)")
    sections.append("===== DYNAMIC CALL SEQUENCES (TRACE) =====\n" + ("\n".join(trace_lines) if trace_lines else "(none)"))

    exit_code = evidence.get("pytest_exit_code")
    pytest_out = (evidence.get("pytest_output") or "").strip()
    sections.append(
        f"===== TEST EXECUTION SUMMARY =====\nexit_code: {exit_code}\n{pytest_out}".rstrip()
    )
    return "\n\n".join(sections) + "\n"
