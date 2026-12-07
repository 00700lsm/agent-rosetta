"""Default .harness scaffold for specification-driven development."""

FILES = {
    ".gitignore": ".venv/\ngenerated/*.json\n",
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
1. Establish project-wide baseline specs first if missing:
   - `requirements.project.prd` (`requirements/prd.md`): overall PRD, goals, actors, scope, and core business process map.
   - `technical.project.stack` (`technical/stack.md`): confirmed tech stack, module structure, build/test tooling.
   - `data.project.schema` (`data/schema.md`): DB engine, core entity/table map, query style, and migration strategy (e.g., Flyway, Alembic, Prisma).
2. Refine `requirements.project.prd` directly into end-to-end business processes (`behavior/`, BDD scenarios and flow continuity). Avoid creating redundant 1:1 `requirements.<domain>.<feature>` files for simple features; split out a dedicated `requirements.*` spec only for complex standalone policies or shared requirements. Then write other supporting specs (`data`, `interface`, `technical`, `quality`, `verification`) as needed.
3. Connect strict prerequisites with `depends_on`, project-wide baselines or adjacent flows with `references` (1-hop reference context), and traceability with `implements` / `verifies`.
4. Maintain a concise `## History` section in each specification (date/version, change summary, rationale, work_id) so intent evolution remains visible.

The actual schema, deployment configuration, and source code remain authoritative where applicable. Markdown should state rules and link to those sources rather than duplicate volatile details.
""",
    "specifications/requirements/README.md": "# Requirements Specifications\n\nKeep the project-wide master PRD in `prd.md` (`id: requirements.project.prd`) with **system purpose (why this system exists)**, the **master actor/role & permission table** (all users, guests, or specific roles), overall scope, and the core business process map. Do not create 1:1 feature requirement files by default—refine normal features directly into `behavior/` BDD flows, and add a separate `requirements.*` spec only for complex standalone policies or shared requirements. Include a brief `## History` section when revised.\n",
    "specifications/behavior/README.md": """# Behavior Specifications

Refine the overall PRD (`requirements.project.prd`) into end-to-end business processes (Domain Flow) from a BDD perspective. Structure each `behavior/` spec around four parts:

1. **Purpose & target users**: why this business process exists (1-3 lines) and who participates with what permissions (`all users`, `guest`, or canonical roles from the PRD/RBAC baseline).
2. **Workflow & role handoffs**: who acts at each step, what changes, and who takes over next.
3. **State-action matrix**: for each state, allowed actions by role, blocked actions, and the guided **next action** on screen.
4. **Work-situation BDD scenarios (Given/When/Then)**: connected end-to-end user journeys rather than isolated feature checks.

Avoid anti-patterns: do not split `REQ-*` items into 1:1 CRUD checklists or mix HTTP status codes (`403`, `409`, etc.) into `behavior/`—keep API error contracts in `interface/` and technical checks in `verification/`. Link adjacent flows via `references` so screens and processes stay cohesive.
""",
    "specifications/data/README.md": "# Data Specifications\n\nKeep the project-wide database overview in `schema.md` (`id: data.project.schema`): DB engine, core entity/table map, migration strategy (e.g., Flyway, Liquibase, Alembic, Prisma, raw SQL), and query conventions (ORM, query builder, SQL). Add domain-specific data specs as needed and link to authoritative migrations or DDL.\n",
    "specifications/interface/README.md": "# Interface Specifications\n\nDefine API, event, integration, compatibility, error, and versioning contracts.\n",
    "specifications/technical/README.md": "# Technical Specifications\n\nKeep the project-wide baseline stack in `stack.md` (`id: technical.project.stack`): language, runtime, framework, module structure, and build/test tooling. Add component or runtime constraint specs as needed.\n",
    "specifications/quality/README.md": "# Quality Specifications\n\nDefine measurable security, performance, reliability, accessibility, UX flow consistency, observability, and operational requirements.\n",
    "specifications/verification/README.md": "# Verification Specifications\n\nDefine how requirements and behavior are checked, including test levels, evidence, and known limitations. For changes involving permissions, state transitions, numeric/financial logic, DB writes, or external input, include an **Adversarial / Abuse-case BDD** section (auth bypass, state tampering, boundary errors, duplicate requests, malicious input) here rather than inside `behavior/`. Point to verified specs with `verifies`.\n",
    "generated/README.md": "# Generated Code Facts\n\nManaged by rosetta scan. These files are observations from static analysis, not normative specifications. Do not edit them manually.\n",
    "work/README.md": "# Work Artifacts\n\nOne directory per work_id contains task state, the original request, selected specification IDs, context manifest, and append-only execution history.\n",
    "graph/README.md": "# Specification Graph\n\nThe generated graph.json is built from specification frontmatter. Never edit it manually. The Markdown files are the source of truth.\n",
}
