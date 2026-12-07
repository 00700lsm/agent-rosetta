from __future__ import annotations

import hashlib
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any



def root_path(path: Path | None = None) -> Path:
    result = (path or Path.cwd()).resolve()
    if not result.is_dir():
        raise ValueError(f"Project directory does not exist: {result}")
    return result


def harness(root: Path) -> Path:
    return root / ".harness"


def work_path(root: Path, work_id: str) -> Path:
    if not work_id or len(work_id) > 64 or not work_id[0].isalnum() or any(not (char.isalnum() or char in "._-") for char in work_id):
        raise ValueError("Invalid work_id: use 1-64 letters, numbers, dots, underscores, or hyphens")
    return harness(root) / "work" / work_id


def read_json(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ValueError(f"Required file not found: {path}") from None
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON in {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError(f"Expected JSON object: {path}")
    return data


def write_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def current_git_sha(root: Path) -> str | None:
    try:
        result = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"], check=True, capture_output=True, text=True)
        return result.stdout.strip() or None
    except (FileNotFoundError, subprocess.CalledProcessError):
        return None


def record(root: Path, work_id: str, event: str, status: str, spec_revision: str | None = None, details: dict[str, Any] | None = None) -> None:
    folder = work_path(root, work_id)
    folder.mkdir(parents=True, exist_ok=True)
    row = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "work_id": work_id,
        "event": event,
        "code_revision": current_git_sha(root),
        "spec_revision": spec_revision,
        "status": status,
        "details": details or {},
    }
    with (folder / "ledger.jsonl").open("a", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def _first_heading(text: str) -> str | None:
    body = text
    if text.startswith("---\n"):
        end = text.find("\n---\n", 4)
        if end >= 0:
            body = text[end + 5:]
    for line in body.splitlines():
        stripped = line.strip()
        if stripped.startswith("#"):
            return stripped.lstrip("#").strip() or None
    return None


def validate_impact(root: Path, work_id: str, *, graph: Any | None = None) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    folder = work_path(root, work_id)
    try:
        impact = read_json(folder / "impact_brief.json")
    except ValueError as exc:
        return [str(exc)], warnings
    if impact.get("schema_version") != "1.0" or impact.get("work_id") != work_id:
        errors.append("impact schema_version/work_id is invalid")
    allowed_fields = {"schema_version", "work_id", "spec_ids", "targets", "excluded", "code_revision"}
    unknown_fields = set(impact) - allowed_fields
    if unknown_fields:
        errors.append("Unsupported impact brief field(s): " + ", ".join(sorted(unknown_fields)))
    spec_ids = impact.get("spec_ids")
    if not isinstance(spec_ids, list) or not spec_ids or any(not isinstance(item, str) for item in spec_ids):
        errors.append("spec_ids must be a non-empty array of specification IDs")
        spec_ids = []
    from .specs import DependencyView, SpecGraph
    loaded_graph = graph if graph is not None else SpecGraph.load(root)
    errors.extend(loaded_graph.errors)
    view = DependencyView(loaded_graph)
    errors.extend(view.approval_errors(spec_ids))
    targets, excluded = impact.get("targets", []), impact.get("excluded", [])
    if not isinstance(targets, list) or not isinstance(excluded, list):
        errors.append("targets and excluded must be arrays")
    elif {json.dumps(x, sort_keys=True, ensure_ascii=False) for x in targets} & {json.dumps(x, sort_keys=True, ensure_ascii=False) for x in excluded}:
        errors.append("targets and excluded contain conflicting entries")
    recorded, current = impact.get("code_revision"), current_git_sha(root)
    if recorded and current and recorded != current:
        warnings.append("code_revision differs from current HEAD; review impact freshness")
    return errors, warnings


def assemble_context(
    root: Path,
    work_id: str,
    token_budget: int | None = None,
    *,
    include_references: bool = True,
    max_depth: int | None = None,
) -> tuple[str, dict[str, Any], list[str]]:
    from .specs import DependencyView, SpecGraph
    graph = SpecGraph.load(root)
    errors, warnings = validate_impact(root, work_id, graph=graph)
    if errors:
        raise ValueError("Context blocked: " + "; ".join(errors))
    base, work = harness(root), work_path(root, work_id)
    impact = read_json(work / "impact_brief.json")
    view = DependencyView(graph)
    selection = view.context_selection(
        impact["spec_ids"],
        include_references=include_references,
        max_depth=max_depth,
    )
    governance = sorted((base / "governance").glob("*.md"), key=lambda item: item.relative_to(root).as_posix())
    task_files = [work / name for name in ("requirements.md", "impact_brief.json") if (work / name).is_file()]

    parts: list[str] = []
    prefix: list[str] = []
    included: list[str] = []

    if governance:
        header = "\n## Governance\n"
        parts.append(header)
        prefix.append(header)
        for path in governance:
            rel = path.relative_to(root).as_posix()
            part = f"\n===== BEGIN {rel} =====\n{path.read_text(encoding='utf-8').rstrip()}\n===== END {rel} =====\n"
            parts.append(part)
            prefix.append(part)
            included.append(rel)

    if selection["summarized"]:
        header = "\n## Prerequisite Summaries (beyond max-depth)\n"
        parts.append(header)
        prefix.append(header)
        for spec_id in selection["summarized"]:
            node = graph.nodes[spec_id]
            path = base / node["path"]
            rel = path.relative_to(root).as_posix()
            heading = _first_heading(path.read_text(encoding="utf-8"))
            summary_lines = [
                f"id: {node['id']}",
                f"type: {node['type']} | status: {node['status']} | version: {node['version']}",
                f"path: {rel}",
            ]
            if heading:
                summary_lines.append(f"title: {heading}")
            part = f"\n===== BEGIN SUMMARY {rel} =====\n" + "\n".join(summary_lines) + f"\n===== END SUMMARY {rel} =====\n"
            parts.append(part)
            prefix.append(part)
            included.append(rel)

    if selection["normative"]:
        header = "\n## Normative Specifications (topological order)\n"
        parts.append(header)
        prefix.append(header)
        for spec_id in selection["normative"]:
            node = graph.nodes[spec_id]
            path = base / node["path"]
            rel = path.relative_to(root).as_posix()
            part = f"\n===== BEGIN {rel} =====\n{path.read_text(encoding='utf-8').rstrip()}\n===== END {rel} =====\n"
            parts.append(part)
            prefix.append(part)
            included.append(rel)

    if selection["referenced"]:
        header = "\n## Referenced Context (1-hop, non-normative)\n"
        parts.append(header)
        prefix.append(header)
        for spec_id in selection["referenced"]:
            node = graph.nodes[spec_id]
            path = base / node["path"]
            rel = path.relative_to(root).as_posix()
            part = (
                f"\n===== BEGIN REFERENCE {rel} (status={node['status']}) =====\n"
                f"{path.read_text(encoding='utf-8').rstrip()}\n"
                f"===== END REFERENCE {rel} =====\n"
            )
            parts.append(part)
            prefix.append(part)
            included.append(rel)

    if task_files:
        parts.append("\n## Task Artifacts\n")
        for path in sorted(task_files, key=lambda item: item.relative_to(root).as_posix()):
            rel = path.relative_to(root).as_posix()
            part = f"\n===== BEGIN {rel} =====\n{path.read_text(encoding='utf-8').rstrip()}\n===== END {rel} =====\n"
            parts.append(part)
            included.append(rel)

    context = "# agent-rosetta assembled context\n" + "".join(parts)
    raw, prefix_raw = context.encode("utf-8"), "".join(prefix).encode("utf-8")
    approx = (len(raw) + 3) // 4
    if token_budget is not None and approx > token_budget:
        warnings.append(f"Approximate token budget exceeded ({approx} > {token_budget}); content was not truncated.")
    normative_all = selection["summarized"] + selection["normative"]
    spec_revision = hashlib.sha256(
        "".join((base / graph.nodes[spec_id]["path"]).read_text(encoding="utf-8") for spec_id in normative_all).encode("utf-8")
    ).hexdigest()
    manifest = {
        "schema_version": "1.0", "work_id": work_id, "code_revision": impact.get("code_revision"),
        "spec_revision": spec_revision, "included_files": included, "excluded_files": [],
        "normative_specs": selection["normative"],
        "summarized_specs": selection["summarized"],
        "referenced_specs": selection["referenced"],
        "serialization_version": "1.0", "prefix_hash": hashlib.sha256(prefix_raw).hexdigest(),
        "context_hash": hashlib.sha256(raw).hexdigest(), "byte_count": len(raw),
        "token_count": None, "approx_tokens": approx,
        "token_count_method": "UTF-8 bytes / 4 approximation; exact tokenizer unavailable",
    }
    (work / "context_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    record(root, work_id, "context_assembled", "completed", spec_revision, {"context_hash": manifest["context_hash"], "prefix_hash": manifest["prefix_hash"]})
    return context, manifest, warnings
