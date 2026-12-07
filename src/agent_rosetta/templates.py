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

Capture intent → Baseline check (tech stack, DB/migration if missing) → Business process (BDD) & typed specifications → Review and approve → Route dependencies → Assemble context → Implement → Verify → Record.

The workflow is flow-based. Start from the end-to-end business process so features connect coherently, author separate typed specs for contracts and constraints, and keep revision history in specifications alongside the append-only work ledger.
""",
    "specifications/README.md": """# Specification System

This directory contains atomic, independently reviewable Markdown specifications. Each normative specification has YAML frontmatter with a stable ID and typed relationships.

Supported types:
- requirements: outcomes, scope, constraints, and acceptance obligations
- behavior: end-to-end business processes (BDD perspective), scenarios, state transitions, and exceptions
- data: data ownership, schema constraints, migration strategy (e.g., Flyway, Liquibase, Alembic, Prisma), and query conventions
- interface: API, event, and integration contracts
- technical: baseline tech stack, architecture, components, runtime, and implementation constraints
- quality: security, performance, reliability, accessibility, UX flow consistency, and operations
- verification: checks and evidence that verify other specifications

Authoring rhythm:
1. If baseline `technical/` or `data/` specs do not exist yet, define the confirmed tech stack, DB/query style, and migration tool first.
2. Start feature design from the end-to-end business process (`behavior/`, BDD scenarios and flow continuity), then write separate supporting specs (`requirements`, `data`, `interface`, `technical`, `quality`, `verification`) as needed.
3. Connect strict prerequisites with `depends_on`, adjacent flows or shared constraints with `references` (1-hop reference context), and traceability with `implements` / `verifies`.
4. Maintain a concise `## History` section in each specification (date/version, change summary, rationale, work_id) so intent evolution remains visible.

The actual schema, deployment configuration, and source code remain authoritative where applicable. Markdown should state rules and link to those sources rather than duplicate volatile details.
""",
    "specifications/requirements/README.md": "# Requirements Specifications\n\nDefine why the change exists, intended outcomes, scope, exclusions, constraints, and acceptance obligations. Include a brief `## History` section when revised.\n",
    "specifications/behavior/README.md": "# Behavior Specifications\n\nStart from the end-to-end business process (Domain Flow) from a BDD perspective: entry point, step-by-step user/system transitions, next actions, and exception paths (Given/When/Then or flow tables). Link adjacent flows via `references` so screens and processes stay cohesive.\n",
    "specifications/data/README.md": "# Data Specifications\n\nDefine database engine, data ownership, integrity rules, schema policy, migration strategy (e.g., Flyway, Liquibase, Alembic, Prisma, raw SQL), transaction boundaries, and query conventions (ORM, query builder, SQL). Establish a baseline spec early if missing, and link to authoritative migrations or DDL.\n",
    "specifications/interface/README.md": "# Interface Specifications\n\nDefine API, event, integration, compatibility, error, and versioning contracts.\n",
    "specifications/technical/README.md": "# Technical Specifications\n\nDefine baseline tech stack (language, runtime, framework, build/test tooling), architecture, component responsibilities, environment, and implementation constraints. Establish a baseline spec early when starting on a repository without one.\n",
    "specifications/quality/README.md": "# Quality Specifications\n\nDefine measurable security, performance, reliability, accessibility, UX flow consistency, observability, and operational requirements.\n",
    "specifications/verification/README.md": "# Verification Specifications\n\nDefine how requirements and behavior are checked, including test levels, evidence, and known limitations. Point to verified specs with `verifies`.\n",
    "generated/README.md": "# Generated Code Facts\n\nManaged by rosetta scan. These files are observations from static analysis, not normative specifications. Do not edit them manually.\n",
    "work/README.md": "# Work Artifacts\n\nOne directory per work_id contains task state, the original request, selected specification IDs, context manifest, and append-only execution history.\n",
    "graph/README.md": "# Specification Graph\n\nThe generated graph.json is built from specification frontmatter. Never edit it manually. The Markdown files are the source of truth.\n",
}
