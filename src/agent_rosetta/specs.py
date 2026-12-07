from __future__ import annotations

import heapq
import json
import re
from collections import defaultdict, deque
from collections.abc import Iterable
from dataclasses import dataclass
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
ID_RE = re.compile(r"^[a-z][a-z0-9]*(?:[._-][a-z0-9]+)*$")


@dataclass(frozen=True)
class EdgePolicy:
    acyclic: bool
    approval_gate: bool
    context_mode: str  # "upstream", "1-hop", "none"
    impact_mode: str  # "transitive", "direct", "none"
    direction: str  # "target_to_source", "source_to_target"
    semantics: str


EDGE_POLICIES: dict[str, EdgePolicy] = {
    "depends_on": EdgePolicy(
        acyclic=True,
        approval_gate=True,
        context_mode="upstream",
        impact_mode="transitive",
        direction="target_to_source",
        semantics="prerequisite -> dependent; changes require downstream review",
    ),
    "references": EdgePolicy(
        acyclic=False,
        approval_gate=False,
        context_mode="1-hop",
        impact_mode="direct",
        direction="source_to_target",
        semantics="informational link; does not impose ordering",
    ),
    "implements": EdgePolicy(
        acyclic=True,
        approval_gate=False,
        context_mode="none",
        impact_mode="direct",
        direction="source_to_target",
        semantics="source specification describes how target specification is realized",
    ),
    "verifies": EdgePolicy(
        acyclic=True,
        approval_gate=False,
        context_mode="none",
        impact_mode="direct",
        direction="source_to_target",
        semantics="source verification specification checks target specification",
    ),
}
RELATIONS = tuple(EDGE_POLICIES.keys())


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


def _kahn_order(node_ids: Iterable[str], edges: Iterable[tuple[str, str]]) -> tuple[list[str], list[str]]:
    subset = set(node_ids)
    adjacency: dict[str, list[str]] = defaultdict(list)
    indegree = {spec_id: 0 for spec_id in subset}
    for source, target in edges:
        if source in subset and target in subset:
            adjacency[source].append(target)
            indegree[target] += 1
    heap = [spec_id for spec_id, degree in indegree.items() if degree == 0]
    heapq.heapify(heap)
    ordered: list[str] = []
    while heap:
        current = heapq.heappop(heap)
        ordered.append(current)
        for child in sorted(adjacency[current]):
            indegree[child] -= 1
            if indegree[child] == 0:
                heapq.heappush(heap, child)
    cyclic = sorted(spec_id for spec_id, degree in indegree.items() if degree > 0)
    return ordered, cyclic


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


@dataclass
class SpecGraph:
    nodes: dict[str, dict[str, Any]]
    edges: list[dict[str, str]]
    errors: list[str]
    warnings: list[str]

    @classmethod
    def load(cls, root: Path) -> SpecGraph:
        nodes, errors = collect_specs(root)
        warnings: list[str] = []
        edges: list[dict[str, str]] = []
        for spec_id, node in sorted(nodes.items()):
            for relation, refs in node["relations"].items():
                policy = EDGE_POLICIES[relation]
                for ref in refs:
                    if ref not in nodes:
                        errors.append(f"{spec_id}: {relation} references unknown specification {ref}")
                        continue
                    if policy.direction == "target_to_source":
                        edges.append({"from": ref, "to": spec_id, "type": relation})
                    else:
                        edges.append({"from": spec_id, "to": ref, "type": relation})
            if node["status"] == "stale":
                warnings.append(f"{spec_id} is marked stale")
        for relation, policy in EDGE_POLICIES.items():
            if not policy.acyclic:
                continue
            rel_edges = [(edge["from"], edge["to"]) for edge in edges if edge["type"] == relation]
            _, cyclic = _kahn_order(nodes.keys(), rel_edges)
            if cyclic:
                errors.append(f"{relation} cycle detected among: " + ", ".join(cyclic))
        sorted_edges = sorted(edges, key=lambda edge: (edge["type"], edge["from"], edge["to"]))
        return cls(nodes=nodes, edges=sorted_edges, errors=errors, warnings=warnings)

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": "1.0",
            "edge_semantics": {relation: policy.semantics for relation, policy in EDGE_POLICIES.items()},
            "nodes": [self.nodes[key] for key in sorted(self.nodes)],
            "edges": list(self.edges),
        }


class DependencyView:
    """DAG validation, approval gate traversal, and deterministic context ordering."""

    def __init__(self, graph: SpecGraph) -> None:
        self.graph = graph

    def _gate_relations(self) -> tuple[str, ...]:
        return tuple(rel for rel, policy in EDGE_POLICIES.items() if policy.approval_gate)

    def _upstream_relations(self) -> tuple[str, ...]:
        return tuple(rel for rel, policy in EDGE_POLICIES.items() if policy.context_mode == "upstream")

    def _one_hop_relations(self) -> tuple[str, ...]:
        return tuple(rel for rel, policy in EDGE_POLICIES.items() if policy.context_mode == "1-hop")

    def topological_order(self, spec_ids: Iterable[str] | None = None) -> list[str]:
        subset = set(self.graph.nodes) if spec_ids is None else {sid for sid in spec_ids if sid in self.graph.nodes}
        upstream = set(self._upstream_relations())
        rel_edges = [(edge["from"], edge["to"]) for edge in self.graph.edges if edge["type"] in upstream]
        ordered, cyclic = _kahn_order(subset, rel_edges)
        return ordered + cyclic

    def prerequisite_depths(self, selected_ids: Iterable[str]) -> tuple[dict[str, int], list[str]]:
        depths: dict[str, int] = {}
        unknown: list[str] = []
        queue: deque[tuple[str, int]] = deque()
        for spec_id in selected_ids:
            if spec_id not in self.graph.nodes:
                if spec_id not in unknown:
                    unknown.append(spec_id)
                continue
            if spec_id not in depths:
                depths[spec_id] = 0
                queue.append((spec_id, 0))
        upstream_rels = self._upstream_relations()
        while queue:
            current, depth = queue.popleft()
            node = self.graph.nodes[current]
            for relation in upstream_rels:
                for dependency in node["relations"].get(relation, []):
                    if dependency in self.graph.nodes and dependency not in depths:
                        depths[dependency] = depth + 1
                        queue.append((dependency, depth + 1))
        return depths, unknown

    def approval_errors(self, selected_ids: Iterable[str]) -> list[str]:
        depths, unknown = self.prerequisite_depths(selected_ids)
        errors = [f"Unknown specification id in impact brief: {spec_id}" for spec_id in unknown]
        gate_rels = self._gate_relations()
        if not gate_rels:
            return errors
        for spec_id in self.topological_order(depths.keys()):
            node = self.graph.nodes[spec_id]
            if node["status"] != "approved":
                errors.append(f"Specification is not approved: {spec_id} (status={node['status']})")
        return errors

    def context_selection(
        self,
        selected_ids: Iterable[str],
        *,
        include_references: bool = True,
        max_depth: int | None = None,
    ) -> dict[str, list[str]]:
        if max_depth is not None and max_depth < 0:
            raise ValueError("max_depth must be non-negative")
        selected = [sid for sid in selected_ids if sid in self.graph.nodes]
        depths, _ = self.prerequisite_depths(selected)
        if max_depth is None:
            normative_ids = set(depths.keys())
            summarized_ids: set[str] = set()
        else:
            normative_ids = {sid for sid, dist in depths.items() if dist <= max_depth}
            summarized_ids = {sid for sid, dist in depths.items() if dist > max_depth}
        referenced_ids: set[str] = set()
        if include_references:
            one_hop_rels = self._one_hop_relations()
            for spec_id in selected:
                node = self.graph.nodes[spec_id]
                for relation in one_hop_rels:
                    for ref in node["relations"].get(relation, []):
                        if ref in self.graph.nodes and ref not in normative_ids and ref not in summarized_ids:
                            referenced_ids.add(ref)
        return {
            "normative": self.topological_order(normative_ids),
            "summarized": self.topological_order(summarized_ids),
            "referenced": sorted(referenced_ids),
        }


def _spec_domain(spec_id: str) -> str | None:
    parts = spec_id.split(".")
    if len(parts) >= 3 and parts[0] in SPEC_TYPES:
        return parts[1]
    return None


def _set_frontmatter_status(path: Path, new_status: str) -> None:
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        raise ValueError(f"{path}: missing YAML frontmatter")
    try:
        end = text.index("\n---\n", 4)
    except ValueError:
        raise ValueError(f"{path}: unterminated YAML frontmatter") from None
    frontmatter = text[4:end]
    body = text[end + 5:]
    if re.search(r"(?m)^status:\s*.*$", frontmatter):
        updated_frontmatter = re.sub(r"(?m)^status:\s*.*$", f"status: {new_status}", frontmatter, count=1)
    else:
        updated_frontmatter = frontmatter.rstrip("\n") + f"\nstatus: {new_status}"
    path.write_text(f"---\n{updated_frontmatter}\n---\n{body}", encoding="utf-8", newline="\n")


class ImpactView:
    """Reverse-edge change impact lookup across specification relations."""

    def __init__(self, graph: SpecGraph) -> None:
        self.graph = graph

    def impact_of(self, spec_id: str) -> dict[str, list[str]]:
        if spec_id not in self.graph.nodes:
            raise ValueError(f"Unknown specification id: {spec_id}")
        result: dict[str, list[str]] = {}
        affected_set: set[str] = {spec_id}
        for relation, policy in EDGE_POLICIES.items():
            if policy.impact_mode != "transitive":
                continue
            adjacency: dict[str, list[str]] = defaultdict(list)
            for edge in self.graph.edges:
                if edge["type"] == relation:
                    adjacency[edge["from"]].append(edge["to"])
            found: set[str] = set()
            queue = deque(adjacency[spec_id])
            while queue:
                current = queue.popleft()
                if current in found:
                    continue
                found.add(current)
                queue.extend(adjacency[current])
            result[relation] = sorted(found)
            affected_set.update(found)

        for relation, policy in EDGE_POLICIES.items():
            if policy.impact_mode != "direct":
                continue
            if policy.direction == "target_to_source":
                direct = {
                    edge["to"]
                    for edge in self.graph.edges
                    if edge["type"] == relation and edge["from"] in affected_set and edge["to"] != spec_id
                }
            else:
                direct = {
                    edge["from"]
                    for edge in self.graph.edges
                    if edge["type"] == relation and edge["to"] in affected_set and edge["from"] != spec_id
                }
            result[relation] = sorted(direct)

        linked_all = {spec_id}
        for items in result.values():
            linked_all.update(items)
        domain = _spec_domain(spec_id)
        if domain is not None:
            result["same_domain_unlinked"] = sorted(
                other_id
                for other_id in self.graph.nodes
                if other_id not in linked_all and _spec_domain(other_id) == domain
            )
        else:
            result["same_domain_unlinked"] = []
        return result


def build_graph(root: Path) -> tuple[dict[str, Any], list[str], list[str]]:
    graph = SpecGraph.load(root)
    return graph.to_dict(), graph.errors, graph.warnings


def write_graph(root: Path) -> tuple[Path, list[str], list[str]]:
    graph = SpecGraph.load(root)
    path = root / ".harness" / GRAPH_PATH
    if graph.errors:
        return path, graph.errors, graph.warnings
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(graph.to_dict(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    return path, graph.errors, graph.warnings


def impact_specs(root: Path, spec_id: str) -> dict[str, list[str]]:
    graph = SpecGraph.load(root)
    if graph.errors:
        raise ValueError("Specification graph invalid: " + "; ".join(graph.errors))
    return ImpactView(graph).impact_of(spec_id)


def dependent_specs(root: Path, spec_id: str) -> list[str]:
    return impact_specs(root, spec_id)["depends_on"]


def approve_specs(
    root: Path,
    *,
    spec_ids: list[str] | None = None,
    work_id: str | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    if not spec_ids and not work_id:
        raise ValueError("Provide at least one --id or --work-id to approve")
    graph = SpecGraph.load(root)
    if graph.errors:
        raise ValueError("Specification graph invalid: " + "; ".join(graph.errors))
    seeds: list[str] = list(spec_ids or [])
    if work_id:
        from .core import read_json, work_path
        impact = read_json(work_path(root, work_id) / "impact_brief.json")
        brief_ids = impact.get("spec_ids")
        if not isinstance(brief_ids, list) or not brief_ids or any(not isinstance(x, str) for x in brief_ids):
            raise ValueError("impact_brief.json spec_ids must be a non-empty array of specification IDs")
        seeds.extend(brief_ids)
    view = DependencyView(graph)
    depths, unknown = view.prerequisite_depths(seeds)
    if unknown:
        raise ValueError("Unknown specification id(s): " + ", ".join(unknown))
    ordered = view.topological_order(depths.keys())
    to_approve = [sid for sid in ordered if graph.nodes[sid]["status"] != "approved"]
    already_approved = [sid for sid in ordered if graph.nodes[sid]["status"] == "approved"]
    if not dry_run and to_approve:
        base = root / ".harness"
        for sid in to_approve:
            _set_frontmatter_status(base / graph.nodes[sid]["path"], "approved")
        write_graph(root)
        if work_id:
            from .core import record
            record(
                root,
                work_id,
                "spec_approved",
                "approved",
                details={"approved": to_approve, "already_approved": already_approved},
            )
    return {
        "dry_run": dry_run,
        "work_id": work_id,
        "approved": to_approve,
        "already_approved": already_approved,
    }
