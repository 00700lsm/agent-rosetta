# Coding Agent Integration

agent-rosetta keeps one project-level workflow and exposes it through each coding agent's native instruction surface. Project constraints and domain context live in .harness/; the single Skill entry point and its detailed workflow references live under the agent skill directory. Adapter files are short entry points, not independent copies of the methodology.

## Supported project surfaces

| Agent | Project instruction | Skill / workflow |
|---|---|---|
| Codex CLI | AGENTS.md | .agents/skills/rosetta/SKILL.md |
| OpenCode | AGENTS.md | .agents/skills/rosetta/SKILL.md |
| Claude Code | CLAUDE.md imports AGENTS.md | .claude/skills/rosetta/SKILL.md |
| Cursor | AGENTS.md, .cursor/rules/rosetta.mdc | .cursor/skills/rosetta/SKILL.md |
| Gemini CLI | GEMINI.md imports AGENTS.md | Shared instructions remain available through AGENTS.md |
| GitHub Copilot | .github/copilot-instructions.md | Shared instructions and workflow link |

The shared .agents/skills/rosetta/SKILL.md is also installed for agents that support the Agent Skills directory convention. Agent support and auto-discovery vary by product and version; an installed file does not guarantee that every client invokes it automatically. When necessary, ask the agent to read the skill explicitly.

## Initialize a project

From the project root:

    uvx --from git+https://github.com/00700lsm/agent-rosetta.git rosetta init --here

By default, init creates .harness/ and installs the shared instructions plus all supported adapters. Select a subset with:

    uvx --from git+https://github.com/00700lsm/agent-rosetta.git rosetta init --here --agents claude,cursor,codex

Supported profile names: generic, codex, opencode, claude, cursor, gemini, copilot, and all. AGENTS.md and the shared skill are installed for every profile selection.

## Run a task

After initialization, start work from the coding agent with:

    /rosetta start

Describe the task naturally after invoking the Skill. The agent owns the workflow: it captures the requirement, drafts BDD-backed design, asks for approval when required, routes the change, assembles context, implements, verifies, and records the result.

The following CLI commands are internal utilities for the Skill, not a user checklist:

- `rosetta scan`
- `rosetta design validate --work-id <work-id>`
- `rosetta design approve --work-id <work-id> --by <actor>`
- `rosetta impact validate --work-id <work-id>`
- `rosetta context --work-id <work-id>`

The agent invokes them when available. If the host does not support Skill slash commands or automatic discovery, explicitly ask it to read `.agents/skills/rosetta/SKILL.md` and execute the `start` procedure. Host support varies; the installed Skill is an instruction package, not an execution runtime.

## Update the CLI and project files

There are two separate update operations:

1. **Refresh the CLI package** — uvx runs a cached isolated environment. Use --refresh to refresh the cached source before running the latest repository code.
2. **Update the project installation** — rosetta update compares managed files against the recorded installation hashes and updates only files that still match the previous managed version.

Preview first:

    uvx --refresh --from git+https://github.com/00700lsm/agent-rosetta.git rosetta update --root . --dry-run

Apply:

    uvx --refresh --from git+https://github.com/00700lsm/agent-rosetta.git rosetta update --root .

Pin a published release tag or a reviewed commit for reproducible installs. Replace the placeholder with an actual tag or commit SHA:

    uvx --from 'git+https://github.com/00700lsm/agent-rosetta.git@<tag-or-commit>' rosetta init --here

For a persistent CLI installation:

    uv tool install --from git+https://github.com/00700lsm/agent-rosetta.git agent-rosetta
    rosetta --help

Upgrade the installed CLI separately from the project files:

    uv tool upgrade agent-rosetta
    rosetta update --root . --dry-run
    rosetta update --root .

For local development of agent-rosetta itself:

    uv sync --extra dev
    uv run pytest -q
    uv run rosetta --help

## Update safety

The installer records hashes in .harness/agent-install.json.

- New adapter files are created only when the target path is absent.
- Existing root instruction files are preserved; agent-rosetta adds a marked managed block.
- A managed block is replaced only when it still matches the previous installed hash.
- A whole managed skill/rule file is updated only when its content still matches the recorded previous version.
- The .harness templates are managed using the same hash check.
- User-edited files or blocks are reported as CONFLICT and left untouched.
- --dry-run does not write project files or the manifest.
- Symlinked paths are rejected to avoid writing outside the project.
- The installer does not modify application source code, existing requirements, user business documents, or generated scan output.

If a conflict is reported, review the local changes manually. The installer deliberately does not attempt semantic merging.

## Scope and limitations

These adapters provide instructions and Skill discovery surfaces. They do not install, configure, or grant permissions to the coding-agent applications themselves. Hooks, MCP servers, model credentials, tool permissions, and autonomous execution settings remain under the user's control.

The CLI does not enforce the workflow at runtime. It prepares the repository so compatible agents can follow the same documented process.
