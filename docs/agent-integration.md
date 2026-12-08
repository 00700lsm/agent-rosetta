# Coding Agent Integration (v1.0 — Rosetta Disputatio)

agent-rosetta keeps one lightweight 2-Layer workflow under `.rosetta/` and exposes it through each coding agent's native instruction surface. Adapter files are thin entry points pointing to the shared Skill.

## Supported project surfaces

| Agent | Project instruction | Skill / workflow |
|---|---|---|
| Codex CLI | `AGENTS.md` | `.agents/skills/rosetta/SKILL.md` |
| OpenCode | `AGENTS.md` | `.agents/skills/rosetta/SKILL.md` |
| Claude Code | `CLAUDE.md` imports `AGENTS.md` | `.claude/skills/rosetta/SKILL.md` |
| Cursor | `AGENTS.md`, `.cursor/rules/rosetta.mdc` | `.cursor/skills/rosetta/SKILL.md` |
| Gemini CLI | `GEMINI.md` imports `AGENTS.md` | Shared instructions via `AGENTS.md` |
| GitHub Copilot | `.github/copilot-instructions.md` | `.github/skills/rosetta/SKILL.md` |

## Initialize a project

From the target project root:

```bash
uvx --from git+https://github.com/00700lsm/agent-rosetta.git rosetta init --here
```

By default, `init` creates `.rosetta/` (with an empty 0-line `precedents.md`, `heat.json`, and `.gitignore`), installs the shared instructions plus all supported adapters, and provisions the project-isolated CLI at `.rosetta/.venv/bin/rosetta`.

Select a subset of profiles:

```bash
uvx --from git+https://github.com/00700lsm/agent-rosetta.git rosetta init --here --agents claude,cursor,codex
```

Skip creating `.rosetta/.venv`:

```bash
uvx --from git+https://github.com/00700lsm/agent-rosetta.git rosetta init --here --no-local-cli
```

Supported profile names: `generic`, `codex`, `opencode`, `claude`, `cursor`, `gemini`, `copilot`, and `all`.

## Run a session

Invoke the Skill from your coding agent:

```text
/rosetta start
```

Available Skill commands:
- `/rosetta start` — full 2-Layer Disputatio loop (Enthymeme Unpacker → 5-line `verdict.yaml` → `lock` / Aquinas-First / `check` / `trace` → Blind Reverse-BDD → Advocatus Diaboli → Human Judge ruling)
- `/rosetta blind` — isolated Blind Reverse-BDD from `rosetta bundle-blind` only
- `/rosetta prosecute` — Advocatus Diaboli audit (7 Informal Fallacies + `.rosetta/precedents.md`)
- `/rosetta precedent` — record a confirmed 3-line precedent via `rosetta precedent add`
- `/rosetta status` — inspect active session, `mprotect` lock, hot symbols, and precedent count

Internal deterministic CLI utilities invoked by the Skill (preferring `.rosetta/.venv/bin/rosetta`):
- `rosetta lock <verdict.yaml>`
- `rosetta check [--allow-tests]`
- `rosetta trace <pytest_target>`
- `rosetta bundle-blind`
- `rosetta precedent add / list`
- `rosetta heat [show | bump | decay]`
- `rosetta status`

## Update the CLI and project files

Preview first:

```bash
uvx --refresh --from git+https://github.com/00700lsm/agent-rosetta.git rosetta update --root . --dry-run
```

Apply:

```bash
uvx --refresh --from git+https://github.com/00700lsm/agent-rosetta.git rosetta update --root .
```

Pin a release tag or commit SHA for reproducible installs:

```bash
uvx --from 'git+https://github.com/00700lsm/agent-rosetta.git@v1.0.0' rosetta init --here
```

## Update safety

The installer records hashes in `.rosetta/agent-install.json`.

- New adapter files are created only when the target path is absent.
- Existing root instruction files are preserved; agent-rosetta adds a marked managed block.
- Managed files and blocks are updated only when their current content still matches the previously recorded hash.
- User-edited managed files or blocks are reported as `CONFLICT` and left untouched.
- `.rosetta/precedents.md`, `.rosetta/heat.json`, and `.rosetta/sessions/` are user/runtime state and are never overwritten by `update`.
- `--dry-run` does not write project files, the manifest, or `.rosetta/.venv`.
- Symlinked paths are rejected to prevent writes outside the project.
