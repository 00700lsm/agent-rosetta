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


def validate_impact(root: Path, work_id: str) -> tuple[list[str], list[str]]:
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
    from .specs import build_graph
    graph, graph_errors, _ = build_graph(root)
    errors.extend(graph_errors)
    nodes = {node["id"]: node for node in graph["nodes"]}
    required = set(spec_ids)
    changed = True
    while changed:
        changed = False
        for spec_id in list(required):
            node = nodes.get(spec_id)
            if node is None:
                errors.append(f"Unknown specification id in impact brief: {spec_id}")
                required.remove(spec_id)
                continue
            for dependency in node["relations"]["depends_on"]:
                if dependency not in required:
                    required.add(dependency)
                    changed = True
    for spec_id in sorted(required):
        node = nodes.get(spec_id)
        if node and node["status"] != "approved":
            errors.append(f"Specification is not approved: {spec_id} (status={node['status']})")
    targets, excluded = impact.get("targets", []), impact.get("excluded", [])
    if not isinstance(targets, list) or not isinstance(excluded, list):
        errors.append("targets and excluded must be arrays")
    elif {json.dumps(x, sort_keys=True, ensure_ascii=False) for x in targets} & {json.dumps(x, sort_keys=True, ensure_ascii=False) for x in excluded}:
        errors.append("targets and excluded contain conflicting entries")
    recorded, current = impact.get("code_revision"), current_git_sha(root)
    if recorded and current and recorded != current:
        warnings.append("code_revision differs from current HEAD; review impact freshness")
    return errors, warnings


def assemble_context(root: Path, work_id: str, token_budget: int | None = None) -> tuple[str, dict[str, Any], list[str]]:
    errors, warnings = validate_impact(root, work_id)
    if errors:
        raise ValueError("Context blocked: " + "; ".join(errors))
    base, work = harness(root), work_path(root, work_id)
    impact = read_json(work / "impact_brief.json")
    from .specs import build_graph
    graph, graph_errors, _ = build_graph(root)
    if graph_errors:
        raise ValueError("Specification graph invalid: " + "; ".join(graph_errors))
    nodes = {node["id"]: node for node in graph["nodes"]}
    required = set(impact["spec_ids"])
    changed = True
    while changed:
        changed = False
        for spec_id in list(required):
            for dependency in nodes[spec_id]["relations"]["depends_on"]:
                if dependency not in required:
                    required.add(dependency)
                    changed = True
    governance = sorted((base / "governance").glob("*.md"))
    specs = [base / nodes[spec_id]["path"] for spec_id in sorted(required)]
    task = [work / name for name in ("requirements.md", "impact_brief.json") if (work / name).is_file()]
    groups = [governance, specs, task]
    parts: list[str] = []
    prefix: list[str] = []
    included: list[str] = []
    for index, group in enumerate(groups):
        for path in sorted(group, key=lambda item: item.relative_to(root).as_posix()):
            rel = path.relative_to(root).as_posix()
            part = f"\n===== BEGIN {rel} =====\n{path.read_text(encoding='utf-8').rstrip()}\n===== END {rel} =====\n"
            parts.append(part)
            included.append(rel)
            if index <= 1:
                prefix.append(part)
    context = "# agent-rosetta assembled context\n" + "".join(parts)
    raw, prefix_raw = context.encode("utf-8"), "".join(prefix).encode("utf-8")
    approx = (len(raw) + 3) // 4
    if token_budget is not None and approx > token_budget:
        warnings.append(f"Approximate token budget exceeded ({approx} > {token_budget}); content was not truncated.")
    spec_revision = hashlib.sha256("".join((base / nodes[spec_id]["path"]).read_text(encoding="utf-8") for spec_id in sorted(required)).encode("utf-8")).hexdigest()
    manifest = {
        "schema_version": "1.0", "work_id": work_id, "code_revision": impact.get("code_revision"),
        "spec_revision": spec_revision, "included_files": included, "excluded_files": [],
        "serialization_version": "1.0", "prefix_hash": hashlib.sha256(prefix_raw).hexdigest(),
        "context_hash": hashlib.sha256(raw).hexdigest(), "byte_count": len(raw),
        "token_count": None, "approx_tokens": approx,
        "token_count_method": "UTF-8 bytes / 4 approximation; exact tokenizer unavailable",
    }
    (work / "context_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    record(root, work_id, "context_assembled", "completed", spec_revision, {"context_hash": manifest["context_hash"], "prefix_hash": manifest["prefix_hash"]})
    return context, manifest, warnings
