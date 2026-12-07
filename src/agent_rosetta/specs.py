from __future__ import annotations

import json
import re
from collections import defaultdict, deque
from pathlib import Path
from typing import Any

import yaml

SPEC_ROOT = Path("specifications")
GRAPH_PATH = Path("graph/graph.json")
SPEC_TYPES = {
    "requirements", "behavior", "data", "interface",
    "technical", "quality", "verification",
}
SPEC_STATUSES = {"draft", "proposed", "approved", "stale", "deprecated"}
RELATIONS = ("depends_on", "references", "implements", "verifies")
ID_RE = re.compile(r"^[a-z][a-z0-9]*(?:[._-][a-z0-9]+)*$")


def _read_spec(path: Path) -> tuple[dict[str, Any], str]:
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        raise ValueError("missing YAML frontmatter")
    try:
        end = text.index("\n---\n", 4)
    except ValueError:
        raise ValueError("unterminated YAML frontmatter") from None
    metadata = yaml.safe_load(text[4:end]) or {}
    if not isinstance(metadata, dict):
        raise ValueError("frontmatter must be a YAML mapping")
    return metadata, text[end + 5:]


def collect_specs(root: Path) -> tuple[dict[str, dict[str, Any]], list[str]]:
    directory = root / ".harness" / SPEC_ROOT
    nodes: dict[str, dict[str, Any]] = {}
    errors: list[str] = []
    if not directory.is_dir():
        return nodes, [f"Missing specification directory: .harness/{SPEC_ROOT.as_posix()}"]
    for path in sorted(directory.rglob("*.md")):
        if path.name.lower() == "readme.md":
            continue
        rel = path.relative_to(root / ".harness").as_posix()
        try:
            metadata, _ = _read_spec(path)
        except (OSError, ValueError, yaml.YAMLError) as exc:
            errors.append(f"{rel}: {exc}")
            continue
        spec_id = metadata.get("id")
        spec_type = metadata.get("type")
        status = metadata.get("status", "draft")
        if not isinstance(spec_id, str) or not ID_RE.fullmatch(spec_id):
            errors.append(f"{rel}: id must be a stable lowercase identifier")
            continue
        if spec_id in nodes:
            errors.append(f"Duplicate specification id: {spec_id} ({nodes[spec_id]['path']}, {rel})")
            continue
        if not isinstance(spec_type, str) or spec_type not in SPEC_TYPES:
            errors.append(f"{rel}: unsupported type {spec_type!r}")
        if not isinstance(status, str) or status not in SPEC_STATUSES:
            errors.append(f"{rel}: unsupported status {status!r}")
        version = metadata.get("version", 1)
        if not isinstance(version, (str, int)) or isinstance(version, bool):
            errors.append(f"{rel}: version must be a string or integer")
        node = {"id": spec_id, "type": spec_type, "status": status,
                "version": version, "path": rel, "relations": {}}
        for relation in RELATIONS:
            refs = metadata.get(relation, [])
            if not isinstance(refs, list) or any(not isinstance(ref, str) for ref in refs):
                errors.append(f"{rel}: {relation} must be a list of specification IDs")
                refs = []
            node["relations"][relation] = sorted(set(refs))
        nodes[spec_id] = node
    return nodes, errors


def build_graph(root: Path) -> tuple[dict[str, Any], list[str], list[str]]:
    nodes, errors = collect_specs(root)
    warnings: list[str] = []
    edges: list[dict[str, str]] = []
    for spec_id, node in sorted(nodes.items()):
        for relation, refs in node["relations"].items():
            for ref in refs:
                if ref not in nodes:
                    errors.append(f"{spec_id}: {relation} references unknown specification {ref}")
                    continue
                if relation == "depends_on":
                    edges.append({"from": ref, "to": spec_id, "type": relation})
                else:
                    edges.append({"from": spec_id, "to": ref, "type": relation})
        if node["status"] == "stale":
            warnings.append(f"{spec_id} is marked stale")
    adjacency: dict[str, list[str]] = defaultdict(list)
    indegree = {spec_id: 0 for spec_id in nodes}
    for edge in edges:
        if edge["type"] == "depends_on":
            adjacency[edge["from"]].append(edge["to"])
            indegree[edge["to"]] += 1
    queue = deque(sorted(spec_id for spec_id, degree in indegree.items() if degree == 0))
    visited = 0
    while queue:
        current = queue.popleft()
        visited += 1
        for child in sorted(adjacency[current]):
            indegree[child] -= 1
            if indegree[child] == 0:
                queue.append(child)
    if visited != len(nodes):
        cyclic = sorted(spec_id for spec_id, degree in indegree.items() if degree > 0)
        errors.append("depends_on cycle detected among: " + ", ".join(cyclic))
    graph = {
        "schema_version": "1.0",
        "edge_semantics": {
            "depends_on": "prerequisite -> dependent; changes require downstream review",
            "references": "informational link; does not impose ordering",
            "implements": "source specification is realized by target specification",
            "verifies": "source verification specification checks target specification",
        },
        "nodes": [nodes[key] for key in sorted(nodes)],
        "edges": sorted(edges, key=lambda edge: (edge["type"], edge["from"], edge["to"])),
    }
    return graph, errors, warnings


def write_graph(root: Path) -> tuple[Path, list[str], list[str]]:
    graph, errors, warnings = build_graph(root)
    if errors:
        return root / ".harness" / GRAPH_PATH, errors, warnings
    path = root / ".harness" / GRAPH_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(graph, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    return path, errors, warnings


def dependent_specs(root: Path, spec_id: str) -> list[str]:
    graph, errors, _ = build_graph(root)
    if errors:
        raise ValueError("Specification graph invalid: " + "; ".join(errors))
    known = {node["id"] for node in graph["nodes"]}
    if spec_id not in known:
        raise ValueError(f"Unknown specification id: {spec_id}")
    reverse: dict[str, list[str]] = defaultdict(list)
    for edge in graph["edges"]:
        if edge["type"] == "depends_on":
            reverse[edge["from"]].append(edge["to"])
    found: set[str] = set()
    queue = deque(reverse[spec_id])
    while queue:
        current = queue.popleft()
        if current in found:
            continue
        found.add(current)
        queue.extend(reverse[current])
    return sorted(found)
