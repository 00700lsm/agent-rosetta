# Specification System and Graph (Prototype)

## Goal

Manage project knowledge as small, typed, independently reviewable Markdown specifications. Specification-Driven Development (SDD) is the overall development approach. BDD is one optional technique for authoring behavior specifications, not a separate peer layer.

## Specification types

| Type | Responsibility |
|---|---|
| requirements | Outcomes, scope, exclusions, constraints, acceptance obligations |
| behavior | Observable behavior, scenarios, state transitions, exceptions |
| data | Data ownership, integrity, schema and migration policy, query conventions |
| interface | API, event, integration, error, compatibility contracts |
| technical | Architecture, component responsibilities, runtime and implementation constraints |
| quality | Security, performance, reliability, accessibility, observability, operations |
| verification | Checks and evidence that verify other specifications |

Do not create a document for every possible topic during initialization. Init creates type directories and guidance only. Add a specification when a confirmed project fact or a task requires it.

## Frontmatter

Every normative specification has YAML frontmatter:

```yaml
---
id: behavior.account.login
type: behavior
status: proposed
version: 1
depends_on:
  - requirements.account.login
references:
  - data.account.schema
implements: []
verifies: []
---
```

- `id`: stable, globally unique lowercase identifier.
- `type`: one of the seven supported specification types.
- `status`: draft, proposed, approved, stale, or deprecated.
- `version`: document revision label; it is not an automatic semantic-versioning engine.
- `depends_on`: prerequisite specification IDs. The graph edge points from prerequisite to dependent.
- `references`: informational links; they do not impose build order.
- `implements`: the current specification describes how the referenced specification is realized.
- `verifies`: the current verification specification checks the referenced specification.

The Markdown document is the source of truth. `.harness/graph/graph.json` is generated and must not be edited manually.

## Graph rules

Relation behavior is defined per edge type via `EdgePolicy` (`DependencyView` and `ImpactView` operate over the same neutral `SpecGraph`):

- `depends_on`: acyclic (`acyclic=True`), blocks context assembly unless approved (`approval_gate=True`), included transitively in topological order (prerequisites first), and traversed transitively in `spec impact`.
- `references`: cycles allowed (`acyclic=False`), does not block approval, included as 1-hop non-normative reference context by default (disable with `--no-references`), and reported directly in `spec impact`.
- `implements`: acyclic (`acyclic=True`), traceability link; reported directly in `spec impact`.
- `verifies`: acyclic (`acyclic=True`), verification link; reported directly in `spec impact`.

When a specification changes, `spec impact` inspects its downstream `depends_on` dependents, chained `verifies`/`implements`/`references` links pointing to the changed spec or any of its `depends_on` dependents, and unlinked specifications sharing the same `<domain>` namespace (`[same-domain (unlinked)]`). Do not automatically rewrite or mark them stale: determine whether their meaning is actually affected, then update status with evidence and review. The graph identifies candidates for revalidation; it does not prove semantic impact.

## Context selection

The task's `impact_brief.json` may contain `spec_ids`:

```json
{
  "schema_version": "1.0",
  "work_id": "login-flow",
  "spec_ids": ["behavior.account.login"],
  "targets": [],
  "excluded": []
}
```

Context assembly includes:
1. Normative specifications: selected specifications and their transitive `depends_on` prerequisites in deterministic topological order (prerequisites before dependents). Use `--max-depth <n>` to summarize prerequisites deeper than `n` hops instead of including full text.
2. Referenced context: direct 1-hop `references` from selected specifications in a separate non-normative section (omit with `--no-references`).

It does not load every specification. The selected IDs and all transitive `depends_on` prerequisites must have `status: approved` before assembly.

## CLI

- `rosetta spec validate`: validate frontmatter, unique IDs, relation targets, and acyclic constraints.
- `rosetta spec graph`: validate and generate `.harness/graph/graph.json`.
- `rosetta spec impact --id <spec-id>`: list downstream `depends_on`, chained `verifies`/`implements`/`references`, and same-domain unlinked review candidates.
- `rosetta spec approve --work-id <id> | --id <spec-id> [--dry-run]`: mark selected specs and transitive `depends_on` prerequisites as `status: approved`, refresh `graph.json`, and record approval in `ledger.jsonl`.
- `rosetta context --work-id <id> [--no-references] [--max-depth N]`: assemble the approved task context in topological order.

## Prototype limitations

- Validation is structural; it cannot determine whether a specification is true, complete, or internally meaningful.
- `depends_on` impact is a candidate set, not a semantic change-impact proof.
- Approval is represented by each Markdown specification's `status: approved`; selected specifications and all transitive prerequisites must be approved before context assembly. Approval is a human review decision, not a cryptographic signature.
- No graph database is required. The graph is rebuilt deterministically from Markdown frontmatter.
