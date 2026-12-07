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

Only `depends_on` participates in DAG cycle detection and prerequisite traversal. Other relation types are traceability links, not ordering constraints.

When a specification changes, inspect its downstream `depends_on` dependents. Do not automatically rewrite or mark them stale: determine whether their meaning is actually affected, then update status with evidence and review. The graph identifies candidates for revalidation; it does not prove semantic impact.

## Context selection

The task's `impact_brief.json` may contain `spec_ids`:

```json
{
  "schema_version": "0.1",
  "work_id": "login-flow",
  "spec_ids": ["behavior.account.login"],
  "specs": [],
  "domains": [],
  "generated": [],
  "targets": [],
  "excluded": []
}
```

Context assembly includes the selected specifications and their transitive `depends_on` prerequisites. It does not load every specification. The selected IDs are validated against the current Markdown source before assembly.

## CLI

- `rosetta spec validate`: validate frontmatter, unique IDs, relation targets, and dependency cycles.
- `rosetta spec graph`: validate and generate `.harness/graph/graph.json`.
- `rosetta spec impact --id <spec-id>`: list downstream specifications that should be reviewed after a change.
- `rosetta context --work-id <id>`: assemble the approved task context, including selected specs and prerequisites.

## Prototype limitations

- Validation is structural; it cannot determine whether a specification is true, complete, or internally meaningful.
- `depends_on` impact is a candidate set, not a semantic change-impact proof.
- There is no automatic stale propagation or approval workflow for individual specifications yet.
- The task-level `design_spec.json` approval snapshot remains for compatibility with the existing task workflow. The long-term source of truth is the typed Markdown specification set.
- No graph database is required. The graph is rebuilt deterministically from Markdown frontmatter.
