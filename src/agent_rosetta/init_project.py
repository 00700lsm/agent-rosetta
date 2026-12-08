"""Initialize the lightweight .rosetta directory without modifying application code."""
from __future__ import annotations

from pathlib import Path

from .core import ROSETTA_DIR, root_path
from .templates import INIT_FILES


def _assert_no_symlink(root: Path, target: Path) -> None:
    current = root
    for part in target.relative_to(root).parts:
        current = current / part
        if current.is_symlink():
            raise ValueError(f"Refusing to write through symlink: {current}")


def initialize(path: Path | None = None) -> tuple[Path, list[str]]:
    root = root_path(path)
    base = root / ROSETTA_DIR
    if base.is_symlink():
        raise ValueError(f"{ROSETTA_DIR} must not be a symlink")
    if base.exists() and not base.is_dir():
        raise ValueError(f"{ROSETTA_DIR} exists and is not a directory")

    statuses: list[str] = []
    sessions_dir = base / "sessions"
    _assert_no_symlink(root, sessions_dir)
    sessions_dir.mkdir(parents=True, exist_ok=True)

    for relative, content in INIT_FILES.items():
        target = base / relative
        _assert_no_symlink(root, target)
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            statuses.append(f"kept {target.relative_to(root).as_posix()}")
            continue
        target.write_text(content, encoding="utf-8", newline="\n")
        statuses.append(f"created {target.relative_to(root).as_posix()}")

    return root, statuses
