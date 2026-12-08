"""Layer 1 memory: Common-Law Precedent Book (.rosetta/precedents.md)."""
from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .core import rosetta_dir

PRECEDENTS_FILE = "precedents.md"
HEADING_RE = re.compile(r"^##\s+판례\s+#(?P<num>\d+)\s+\[(?P<fallacies>[^\]]+)\]\s+\((?P<date>[^)]+)\)\s*$")

CANONICAL_FALLACIES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("선결문제 요구", ("1", "begging_the_question", "circular", "순환논증", "선결문제")),
    ("애매어의 오류", ("2", "equivocation", "애매어")),
    ("허수아비 공격", ("3", "strawman", "허수아비")),
    ("논점 일탈", ("4", "red_herring", "논점이탈", "논점 일탈")),
    ("성급한 일반화", ("5", "hasty_generalization", "일반화", "성급한 일반화")),
    ("침묵으로부터의 논증", ("6", "argument_from_silence", "침묵")),
    ("비약의 오류", ("7", "non_sequitur", "비약")),
)


def precedents_path(root: Path) -> Path:
    return rosetta_dir(root) / PRECEDENTS_FILE


def normalize_fallacy(raw: str) -> str:
    cleaned = raw.strip()
    if not cleaned:
        raise ValueError("Fallacy label must be non-empty")
    lower = cleaned.lower().replace("-", "_").replace(" ", "_")
    for canonical, aliases in CANONICAL_FALLACIES:
        if cleaned == canonical:
            return canonical
        for alias in aliases:
            if lower == alias.lower().replace(" ", "_") or alias in cleaned:
                return canonical
    valid = ", ".join(name for name, _ in CANONICAL_FALLACIES)
    raise ValueError(f"Unknown fallacy {raw!r}. Use one of the 7 fallacies (or 1-7): {valid}")


def list_precedents(root: Path) -> list[dict[str, Any]]:
    path = precedents_path(root)
    if not path.is_file():
        return []
    text = path.read_text(encoding="utf-8")
    if not text.strip():
        return []
    entries: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None
    for line in text.splitlines():
        match = HEADING_RE.match(line.strip())
        if match:
            if current is not None:
                entries.append(current)
            current = {
                "number": int(match.group("num")),
                "fallacies": [item.strip() for item in match.group("fallacies").split("/") if item.strip()],
                "date": match.group("date").strip(),
                "incident": "",
                "principle": "",
                "golden_test": None,
            }
            continue
        if current is None:
            continue
        stripped = line.strip()
        if stripped.startswith("- 사건:"):
            current["incident"] = stripped[len("- 사건:"):].strip()
        elif stripped.startswith("- 확정 원칙:"):
            current["principle"] = stripped[len("- 확정 원칙:"):].strip()
        elif stripped.startswith("- 골든 테스트:"):
            current["golden_test"] = stripped[len("- 골든 테스트:"):].strip().strip("`")
    if current is not None:
        entries.append(current)
    return entries


def _single_line(label: str, text: str) -> str:
    cleaned = " ".join(text.strip().splitlines()).strip()
    if not cleaned:
        raise ValueError(f"{label} must be non-empty")
    return cleaned


def add_precedent(
    root: Path,
    *,
    fallacies: list[str],
    incident: str,
    principle: str,
    golden_test: str | None = None,
    date_str: str | None = None,
) -> dict[str, Any]:
    if not fallacies:
        raise ValueError("Provide at least one --fallacy (1-7 or canonical name)")
    normalized: list[str] = []
    for item in fallacies:
        name = normalize_fallacy(item)
        if name not in normalized:
            normalized.append(name)
    incident_line = _single_line("incident", incident)
    principle_line = _single_line("principle", principle)
    date_label = (date_str or datetime.now(timezone.utc).strftime("%Y-%m-%d")).strip()

    existing = list_precedents(root)
    next_num = max((item["number"] for item in existing), default=0) + 1
    header = f"## 판례 #{next_num:03d} [{' / '.join(normalized)}] ({date_label})"
    lines = [
        header,
        f"- 사건: {incident_line}",
        f"- 확정 원칙: {principle_line}",
    ]
    clean_golden = golden_test.strip().strip("`") if golden_test and golden_test.strip() else None
    if clean_golden:
        lines.append(f"- 골든 테스트: `{clean_golden}`")
    block = "\n".join(lines) + "\n"

    path = precedents_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    current_text = path.read_text(encoding="utf-8") if path.is_file() else ""
    if current_text.strip():
        updated = current_text.rstrip("\n") + "\n\n" + block
    else:
        updated = block
    path.write_text(updated, encoding="utf-8", newline="\n")

    return {
        "number": next_num,
        "fallacies": normalized,
        "date": date_label,
        "incident": incident_line,
        "principle": principle_line,
        "golden_test": clean_golden,
        "path": path.relative_to(root).as_posix(),
    }
