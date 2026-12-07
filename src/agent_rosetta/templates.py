"""Default .harness scaffold. Templates deliberately contain no guessed project facts."""

FILES = {
    "00_static/rail.md": """# Development Rail

Requirement → Design → Route → Context → Implement → Verify → Record

## Translation protocol
1. Preserve the user's original request in requirements.md.
2. Translate intent into objectives and Given/When/Then scenarios.
3. Identify implicit conditions, branches, exceptions, dependencies, and unknowns.
4. Never silently resolve a blocking ambiguity. Record it in open_questions.
5. Separate AI-proposed assumptions from user-confirmed facts.
6. Do not implement before the design revision is explicitly approved.
7. Route selects relevant specs, domains, code targets, and verification targets.
8. Context contains only approved and validated task inputs.
9. Verify business behavior and technical constraints, not only unit-test success.
10. Record evidence and remaining uncertainty.

## Responsibility boundaries
- BDD describes intended behavior.
- Contracts describe agreements and operation constraints.
- DbC expresses preconditions, postconditions, and invariants where useful.
- TDD tests implementation details.
- CLI validation checks structure and references, not semantic truth.
""",
    "00_static/invariants.md": """# Global Invariants

Add only project-wide rules confirmed by the project owner.

- Do not invent business rules, technical constraints, or existing system behavior.
- Preserve user changes outside the approved task scope.
- Treat generated scan output as observed code facts, not normative requirements.
- Treat unresolved blocking questions as implementation blockers.
- Do not claim semantic correctness from structural validation alone.
""",
    "01_specs/stack.md": """# Stack Specification

Record confirmed language, framework, runtime, package manager, and supported versions.

Do not guess values. Link to authoritative project configuration where practical.
""",
    "01_specs/db.md": """# Database Specification

Record confirmed data ownership, transaction boundaries, integrity rules, naming conventions, indexing policy, and migration policy.

The actual schema remains defined by migrations, ORM metadata, or database DDL. Do not duplicate live column definitions here.
""",
    "01_specs/backend.md": """# Backend Specification

Record confirmed backend layering, API conventions, service boundaries, error handling, security, and observability rules.
""",
    "01_specs/frontend.md": """# Frontend Specification

Record confirmed application structure, state ownership, routing, component boundaries, accessibility, and client-server interaction rules.
""",
    "01_specs/design.md": """# Design Specification

Record confirmed UI/UX principles, design tokens source, accessibility requirements, and component usage rules.

Do not invent design tokens or visual rules.
""",
    "01_domains/README.md": """# Domain Specifications

Create one directory per confirmed business domain. Each domain contains flow.md and contracts.yaml.

contracts.yaml maps domain features to code symbols and selected technical specs through optional spec_refs. Do not create domain assumptions during init.
""",
    "01_domains/relations/README.md": """# Cross-domain Relations

Add only confirmed relationships between business domains.
""",
    "02_generated/README.md": """# Generated Code Facts

Managed by rosetta scan. Generated files are observations from static analysis, not normative specifications. Do not edit them manually.
""",
    "03_work/README.md": """# Work Artifacts

Create one directory per work_id with task.json (current status, priority, and next action), requirements.md, design_spec.json, and impact_brief.json. context_manifest.json is generated during context assembly; ledger.jsonl is append-only execution history.
""",
}
