"""Minimal .rosetta scaffold for Rosetta Disputatio v1.0."""
from __future__ import annotations

import json

from .heat import default_heat_data

# Files created once by `rosetta init` (never overwritten if already present).
INIT_FILES: dict[str, str] = {
    ".gitignore": ".venv/\nactive_session\n",
    # Section 3.5: Common-Law Precedent Book starts as a completely empty (0-line) file.
    "precedents.md": "",
    "heat.json": json.dumps(default_heat_data(), ensure_ascii=False, indent=2) + "\n",
}

# Managed .rosetta files synced by `rosetta update` hash checks (excludes user state).
MANAGED_ROSETTA_FILES: dict[str, str] = {
    ".gitignore": INIT_FILES[".gitignore"],
}

# Backward-friendly alias used by init_project.
FILES = INIT_FILES
