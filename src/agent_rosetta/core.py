"""Shared path, session, JSON, and git utilities for Rosetta Disputatio v1.0."""
from __future__ import annotations

import json
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROSETTA_DIR = ".rosetta"
ACTIVE_SESSION_FILE = "active_session"
SESSION_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def root_path(path: Path | None = None) -> Path:
    result = (path or Path.cwd()).resolve()
    if not result.is_dir():
        raise ValueError(f"Project directory does not exist: {result}")
    return result


def rosetta_dir(root: Path) -> Path:
    return root / ROSETTA_DIR


def validate_session_id(session_id: str) -> str:
    if not session_id or not SESSION_ID_RE.fullmatch(session_id):
        raise ValueError(
            "Invalid session_id: use 1-64 letters, numbers, dots, underscores, or hyphens"
        )
    return session_id


def slugify_session_id(text: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", text.strip().lower()).strip("-")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    if slug:
        return validate_session_id(f"{slug[:40].rstrip('-')}-{stamp}")
    return validate_session_id(f"session-{stamp}")


def session_dir(root: Path, session_id: str) -> Path:
    validate_session_id(session_id)
    return rosetta_dir(root) / "sessions" / session_id


def active_session_file(root: Path) -> Path:
    return rosetta_dir(root) / ACTIVE_SESSION_FILE


def set_active_session(root: Path, session_id: str) -> None:
    validate_session_id(session_id)
    path = active_session_file(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(session_id + "\n", encoding="utf-8", newline="\n")


def get_active_session(root: Path) -> str | None:
    path = active_session_file(root)
    if not path.is_file():
        return None
    raw = path.read_text(encoding="utf-8").strip()
    if not raw:
        return None
    return validate_session_id(raw)


def resolve_session_id(root: Path, session_id: str | None = None) -> str:
    if session_id:
        return validate_session_id(session_id)
    active = get_active_session(root)
    if not active:
        raise ValueError("No active session found. Run `rosetta lock <verdict.yaml>` first or pass --session.")
    return active


def read_json(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ValueError(f"Required file not found: {path}") from None
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON in {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError(f"Expected JSON object: {path}")
    return data


def write_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def current_git_sha(root: Path) -> str | None:
    try:
        result = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "HEAD"],
            check=True,
            capture_output=True,
            text=True,
        )
        return result.stdout.strip() or None
    except (FileNotFoundError, subprocess.CalledProcessError):
        return None
