"""Default .harness scaffold for specification-driven development."""

FILES = {
    "governance/principles.md": """# Development Principles

- Preserve the user's original intent; retain the source request.
- Treat confirmed facts, assumptions, proposals, and open questions separately.
- Do not invent project facts. Unknown values remain explicit.
- Specifications are the normative source for intended behavior and constraints.
- Generated observations are evidence about code, not normative specifications.
- Structural validation does not establish semantic correctness.
- Require explicit user approval for material behavior, security, data, or compatibility decisions.
""",
    "governance/collaboration.md": """# Collaboration Specification

Record confirmed collaboration rules: ownership, review responsibilities, branch and merge policy, agent permissions, approval gates, and conflict resolution.

Do not assume a team structure or workflow that has not been confirmed.
""",
    "governance/workflow.md": """# Development Workflow

Specification-Driven Development coordinates the lifecycle:

Capture intent → Create/revise specifications → Review and approve → Route dependencies → Assemble context → Implement → Verify → Record.

The workflow is flow-based. It does not require an autonomous agent loop. Keep approval and execution evidence explicit.
""",
    "specifications/README.md": """# Specification System

This directory contains atomic, independently reviewable Markdown specifications. Each normative specification has YAML frontmatter with a stable ID and typed relationships.

Supported types:
- requirements: outcomes, scope, constraints, and acceptance obligations
- behavior: observable behavior, scenarios, state transitions, and exceptions
- data: data ownership, schema constraints, migrations, and query policy
- interface: API, event, and integration contracts
- technical: architecture, components, runtime, and implementation constraints
- quality: security, performance, reliability, accessibility, and operations
- verification: checks and evidence that verify other specifications

BDD is an optional technique for writing behavior specifications, not a peer document category or mandatory syntax. SDD is the overall Specification-Driven Development approach, not a separate specification type.

The actual schema, deployment configuration, and source code remain authoritative where applicable. Markdown should state rules and link to those sources rather than duplicate volatile details.
""",
    "specifications/requirements/README.md": "# Requirements Specifications\n\nDefine why the change exists, intended outcomes, scope, exclusions, constraints, and acceptance obligations.\n",
    "specifications/behavior/README.md": "# Behavior Specifications\n\nDefine externally observable behavior. Use scenarios, examples, decision tables, or state transitions as appropriate; Given/When/Then is optional.\n",
    "specifications/data/README.md": "# Data Specifications\n\nDefine data ownership, integrity rules, schema policy, migration policy, transaction boundaries, and query conventions. Link to authoritative migrations or DDL.\n",
    "specifications/interface/README.md": "# Interface Specifications\n\nDefine API, event, integration, compatibility, error, and versioning contracts.\n",
    "specifications/technical/README.md": "# Technical Specifications\n\nDefine architecture, component responsibilities, runtime, framework, environment, and implementation constraints.\n",
    "specifications/quality/README.md": "# Quality Specifications\n\nDefine measurable security, performance, reliability, accessibility, observability, and operational requirements.\n",
    "specifications/verification/README.md": "# Verification Specifications\n\nDefine how requirements and behavior are checked, including test levels, evidence, and known limitations.\n",
    "generated/README.md": "# Generated Code Facts\n\nManaged by rosetta scan. These files are observations from static analysis, not normative specifications. Do not edit them manually.\n",
    "work/README.md": "# Work Artifacts\n\nOne directory per work_id contains task state, the original request, task-specific design/behavior artifacts, impact selection, context manifest, and append-only execution history.\n",
    "graph/README.md": "# Specification Graph\n\nThe generated graph.json is built from specification frontmatter. Never edit it manually. The Markdown files are the source of truth.\n",
}
