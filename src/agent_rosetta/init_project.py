from __future__ import annotations

from pathlib import Path

from .core import root_path
from .templates import FILES


def _assert_no_symlink(root: Path, target: Path) -> None:
    current = root
    for part in target.relative_to(root).parts:
        current = current / part
        if current.is_symlink():
            raise ValueError(f"Refusing to write through symlink: {current}")


def initialize(path: Path | None = None) -> tuple[Path, list[str]]:
    root = root_path(path)
    harness = root / ".harness"
    if harness.is_symlink():
        raise ValueError(".harness must not be a symlink")
    if harness.exists() and not harness.is_dir():
        raise ValueError(".harness exists and is not a directory")
    statuses: list[str] = []
    for relative, content in FILES.items():
        target = harness / relative
        _assert_no_symlink(root, target)
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            statuses.append(f"kept {target.relative_to(root)}")
            continue
        target.write_text(content, encoding="utf-8", newline="\n")
        statuses.append(f"created {target.relative_to(root)}")
    for directory in ("01_domains/relations", "02_generated", "03_work"):
        target = harness / directory
        _assert_no_symlink(root, target)
        target.mkdir(parents=True, exist_ok=True)
    return root, statuses
