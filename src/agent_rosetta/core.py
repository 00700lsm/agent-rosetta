from __future__ import annotations

import hashlib
import json
import math
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

WORK_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")


def root_path(path: Path | None = None) -> Path:
    result = (path or Path.cwd()).resolve()
    if not result.is_dir():
        raise ValueError(f"Project directory does not exist: {result}")
    return result


def harness(root: Path) -> Path:
    return root / ".harness"


def work_path(root: Path, work_id: str) -> Path:
    if not WORK_ID_RE.fullmatch(work_id):
        raise ValueError("Invalid work_id: use 1-64 letters, numbers, dots, underscores, or hyphens")
    base = harness(root)
    # Preserve projects initialized by older releases; fresh scaffolds use work/.
    folder = "03_work" if (base / "03_work").is_dir() else "work"
    return base / folder / work_id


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


def revision(data: dict[str, Any]) -> str:
    body = {key: value for key, value in data.items() if key != "approval"}
    canonical = json.dumps(body, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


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


def validate_design(root: Path, work_id: str, require_approved: bool = False) -> tuple[list[str], list[str], str]:
    path = work_path(root, work_id) / "design_spec.json"
    errors: list[str] = []
    warnings: list[str] = []
    try:
        data = read_json(path)
    except ValueError as exc:
        return [str(exc)], warnings, ""

    required = ("schema_version", "work_id", "feature", "objectives", "scenarios", "contracts", "open_questions", "assumptions", "approval")
    for key in required:
        if key not in data:
            errors.append(f"Missing required field: {key}")
    if data.get("schema_version") != "0.1":
        errors.append("schema_version must be '0.1'")
    if data.get("work_id") != work_id:
        errors.append("work_id does not match work directory")
    for key in ("objectives", "scenarios", "contracts", "open_questions", "assumptions"):
        if key in data and not isinstance(data[key], list):
            errors.append(f"{key} must be an array")

    objectives = data.get("objectives", [])
    scenarios = data.get("scenarios", [])
    objective_ids = {x.get("id") for x in objectives if isinstance(x, dict)}
    covered: set[Any] = set()
    for i, scenario in enumerate(scenarios):
        if not isinstance(scenario, dict):
            errors.append(f"scenarios[{i}] must be an object")
            continue
        for key in ("given", "when", "then"):
            if not scenario.get(key):
                errors.append(f"scenarios[{i}] requires non-empty {key}")
        refs = scenario.get("objective_refs", [])
        if not isinstance(refs, list):
            errors.append(f"scenarios[{i}].objective_refs must be an array")
        else:
            covered.update(refs)
            for ref in refs:
                if ref not in objective_ids:
                    errors.append(f"Scenario references unknown objective: {ref}")
    for item in objectives:
        if not isinstance(item, dict) or not item.get("id"):
            errors.append("Every objective must be an object with an id")
        elif item["id"] not in covered:
            errors.append(f"Objective is not covered by any scenario: {item['id']}")

    for i, contract in enumerate(data.get("contracts", [])):
        if not isinstance(contract, dict) or not contract.get("feature_id") or not contract.get("change"):
            errors.append(f"contracts[{i}] requires feature_id and change")
    for i, question in enumerate(data.get("open_questions", [])):
        if not isinstance(question, dict):
            errors.append(f"open_questions[{i}] must be an object")
        elif question.get("blocking") is True and question.get("resolved") is not True:
            warnings.append(f"Blocking open question remains unresolved: {question.get('question', i)}")

    rev = revision(data)
    approval = data.get("approval") if isinstance(data.get("approval"), dict) else {}
    if approval.get("status") == "approved":
        if approval.get("approved_spec_revision") != rev:
            errors.append("Approved spec_revision does not match current design body; approval is stale")
        if not approval.get("approved_by") or not approval.get("approved_at"):
            errors.append("Approved design requires approved_by and approved_at")
    elif require_approved:
        errors.append("Design has not been approved")
    if require_approved and any("Blocking open question remains" in w for w in warnings):
        errors.append("Cannot use design with unresolved blocking questions")
    return errors, warnings, rev


def approve_design(root: Path, work_id: str, approved_by: str) -> str:
    if not approved_by.strip():
        raise ValueError("--by must identify the approving user")
    errors, warnings, rev = validate_design(root, work_id)
    if errors:
        raise ValueError("Design validation failed: " + "; ".join(errors))
    if any("Blocking open question remains" in w for w in warnings):
        raise ValueError("Cannot approve while blocking questions remain")
    path = work_path(root, work_id) / "design_spec.json"
    data = read_json(path)
    data["approval"] = {
        "status": "approved",
        "approved_by": approved_by.strip(),
        "approved_at": datetime.now(timezone.utc).isoformat(),
        "approved_spec_revision": rev,
    }
    write_json(path, data)
    record(root, work_id, "design_approved", "approved", rev, {"approved_by": approved_by.strip()})
    return rev


def validate_impact(root: Path, work_id: str) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    folder = work_path(root, work_id)
    try:
        impact = read_json(folder / "impact_brief.json")
    except ValueError as exc:
        return [str(exc)], warnings
    design_errors, _, _ = validate_design(root, work_id, require_approved=True)
    errors.extend(design_errors)
    if impact.get("schema_version") != "0.1" or impact.get("work_id") != work_id:
        errors.append("impact schema_version/work_id is invalid")
    if impact.get("design_ref", "design_spec.json") != "design_spec.json":
        errors.append("design_ref must be design_spec.json")

    specs, domains, generated = (impact.get(k, []) for k in ("specs", "domains", "generated"))
    spec_ids = impact.get("spec_ids", [])
    if not isinstance(spec_ids, list) or any(not isinstance(item, str) for item in spec_ids):
        errors.append("spec_ids must be an array of specification IDs")
        spec_ids = []
    if spec_ids:
        from .specs import build_graph
        graph, graph_errors, _ = build_graph(root)
        errors.extend(graph_errors)
        known = {node["id"] for node in graph["nodes"]}
        for spec_id in spec_ids:
            if spec_id not in known:
                errors.append(f"Unknown specification id in impact brief: {spec_id}")
    for field, values in (("specs", specs), ("domains", domains), ("generated", generated)):
        if not isinstance(values, list) or any(not isinstance(x, str) for x in values):
            errors.append(f"{field} must be an array of strings")
    specs_dir = harness(root) / "01_specs"  # legacy compatibility
    for name in specs if isinstance(specs, list) else []:
        if not (specs_dir / f"{name}.md").is_file():
            errors.append(f"Missing spec file: 01_specs/{name}.md")
    domains_dir = harness(root) / "01_domains"
    for name in domains if isinstance(domains, list) else []:
        domain = domains_dir / name
        if not domain.is_dir() or not (domain / "flow.md").is_file() or not (domain / "contracts.yaml").is_file():
            errors.append(f"Domain requires flow.md and contracts.yaml: {name}")
            continue
        try:
            contract_data = yaml.safe_load((domain / "contracts.yaml").read_text(encoding="utf-8")) or {}
        except yaml.YAMLError as exc:
            errors.append(f"Invalid YAML in {name}/contracts.yaml: {exc}")
            continue
        for feature in contract_data.get("features", []) if isinstance(contract_data, dict) else []:
            if not isinstance(feature, dict):
                errors.append(f"Invalid feature entry in {name}/contracts.yaml")
                continue
            for ref in feature.get("spec_refs", []) or []:
                if not (specs_dir / f"{ref}.md").is_file():
                    errors.append(f"Invalid spec_refs entry: {ref} ({name})")

    allowed = {"symbols.json", "deps.json", "interfaces.json"}
    for name in generated if isinstance(generated, list) else []:
        candidates = (harness(root) / "generated" / name, harness(root) / "02_generated" / name)
        if name not in allowed or not any(path.is_file() for path in candidates):
            errors.append(f"Missing or unsupported generated artifact: {name}")
    targets, excluded = impact.get("targets", []), impact.get("excluded", [])
    if isinstance(targets, list) and isinstance(excluded, list):
        a = {json.dumps(x, sort_keys=True, ensure_ascii=False) for x in targets}
        b = {json.dumps(x, sort_keys=True, ensure_ascii=False) for x in excluded}
        if a & b:
            errors.append("targets and excluded contain conflicting entries")
    recorded, current = impact.get("code_revision"), current_git_sha(root)
    if recorded and current and recorded != current:
        warnings.append("code_revision differs from current HEAD; review impact freshness")
    return errors, warnings


def assemble_context(root: Path, work_id: str, token_budget: int | None = None) -> tuple[str, dict[str, Any], list[str]]:
    design_errors, _, rev = validate_design(root, work_id, require_approved=True)
    impact_errors, warnings = validate_impact(root, work_id)
    if design_errors or impact_errors:
        raise ValueError("Context blocked: " + "; ".join(design_errors + impact_errors))
    base, work = harness(root), work_path(root, work_id)
    impact = read_json(work / "impact_brief.json")
    static = sorted((base / "governance").glob("*.md"))
    static.extend(sorted((base / "00_static").glob("*.md")))
    specs = [base / "01_specs" / f"{x}.md" for x in sorted(impact.get("specs", []))]
    selected_ids = impact.get("spec_ids", [])
    if selected_ids:
        from .specs import build_graph
        graph, graph_errors, _ = build_graph(root)
        if graph_errors:
            raise ValueError("Specification graph invalid: " + "; ".join(graph_errors))
        nodes = {node["id"]: node for node in graph["nodes"]}
        required = set(selected_ids)
        changed = True
        while changed:
            changed = False
            for spec_id in list(required):
                for dependency in nodes[spec_id]["relations"]["depends_on"]:
                    if dependency not in required:
                        required.add(dependency)
                        changed = True
        specs.extend(base / nodes[spec_id]["path"] for spec_id in sorted(required))
    domains: list[Path] = []
    for name in sorted(impact.get("domains", [])):
        domain = base / "01_domains" / name
        domains.extend(p for p in (domain / "flow.md", domain / "contracts.yaml") if p.is_file())
    generated = []
    for name in sorted(impact.get("generated", [])):
        current = base / "generated" / name
        legacy = base / "02_generated" / name
        selected = current if current.is_file() else legacy
        if selected.is_file():
            generated.append(selected)
    task = [work / x for x in ("requirements.md", "design_spec.json", "impact_brief.json") if (work / x).is_file()]
    groups = [static, specs, domains, generated, task]
    parts: list[str] = []
    prefix: list[str] = []
    included: list[str] = []
    for index, group in enumerate(groups):
        for path in sorted(group, key=lambda p: p.relative_to(root).as_posix()):
            rel = path.relative_to(root).as_posix()
            part = f"\n===== BEGIN {rel} =====\n{path.read_text(encoding='utf-8').rstrip()}\n===== END {rel} =====\n"
            parts.append(part)
            included.append(rel)
            if index <= 2:
                prefix.append(part)
    text = "# agent-rosetta assembled context\n" + "".join(parts)
    raw, prefix_raw = text.encode("utf-8"), "".join(prefix).encode("utf-8")
    approx = math.ceil(len(raw) / 4)
    if token_budget is not None and approx > token_budget:
        warnings.append(f"Approximate token budget exceeded ({approx} > {token_budget}); content was not truncated.")
    manifest = {
        "schema_version": "0.1", "work_id": work_id,
        "code_revision": impact.get("code_revision"), "spec_revision": rev,
        "included_files": included, "excluded_files": [],
        "serialization_version": "0.1",
        "prefix_hash": hashlib.sha256(prefix_raw).hexdigest(),
        "context_hash": hashlib.sha256(raw).hexdigest(),
        "byte_count": len(raw), "token_count": None, "approx_tokens": approx,
        "token_count_method": "UTF-8 bytes / 4 approximation; exact tokenizer unavailable",
    }
    (work / "context_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    record(root, work_id, "context_assembled", "completed", rev, {"context_hash": manifest["context_hash"], "prefix_hash": manifest["prefix_hash"]})
    return text, manifest, warnings
