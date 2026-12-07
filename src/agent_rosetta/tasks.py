from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .core import harness, record, work_path

STATUSES = (
    "planned",
    "designing",
    "awaiting_approval",
    "ready",
    "in_progress",
    "blocked",
    "verifying",
    "completed",
    "cancelled",
)
PRIORITIES = ("low", "normal", "high", "urgent")
ACTIVE_STATUSES = tuple(x for x in STATUSES if x not in {"completed", "cancelled"})


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _task_file(root: Path, work_id: str) -> Path:
    return work_path(root, work_id) / "task.json"


def _infer_legacy(root: Path, work_id: str) -> dict[str, Any]:
    folder = work_path(root, work_id)
    status = "planned"
    next_action = "요구사항과 작업 범위를 정리한다."
    design_file = folder / "design_spec.json"
    if design_file.is_file():
        try:
            design = json.loads(design_file.read_text(encoding="utf-8"))
            approval = design.get("approval", {}) if isinstance(design, dict) else {}
            if approval.get("status") == "approved":
                status, next_action = "ready", "영향 범위를 분석하고 구현 컨텍스트를 구성한다."
            else:
                status, next_action = "awaiting_approval", "설계 명세를 검토하고 승인 여부를 결정한다."
        except (OSError, json.JSONDecodeError):
            status, next_action = "blocked", "손상된 design_spec.json을 확인한다."
    if (folder / "context_manifest.json").is_file() and status == "ready":
        status, next_action = "in_progress", "구현을 이어서 진행하고 검증한다."
    return {
        "schema_version": 1,
        "work_id": work_id,
        "title": work_id,
        "status": status,
        "priority": "normal",
        "created_at": datetime.fromtimestamp(folder.stat().st_ctime, timezone.utc).isoformat(),
        "updated_at": datetime.fromtimestamp(folder.stat().st_mtime, timezone.utc).isoformat(),
        "next_action": next_action,
        "blocked_reason": None,
        "legacy": True,
    }


def create_task(root: Path, work_id: str, title: str, priority: str = "normal") -> dict[str, Any]:
    if priority not in PRIORITIES:
        raise ValueError(f"priority must be one of: {', '.join(PRIORITIES)}")
    folder = work_path(root, work_id)
    folder.mkdir(parents=True, exist_ok=True)
    path = _task_file(root, work_id)
    if path.exists():
        raise ValueError(f"Task already exists: {work_id}")
    now = _now()
    task = {
        "schema_version": 1,
        "work_id": work_id,
        "title": title.strip() or work_id,
        "status": "planned",
        "priority": priority,
        "created_at": now,
        "updated_at": now,
        "next_action": "원본 요구사항을 기록하고 필요한 명세 초안을 작성한다.",
        "blocked_reason": None,
    }
    path.write_text(json.dumps(task, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    record(root, work_id, "task_created", "planned", details={"title": task["title"], "priority": priority})
    return task


def get_task(root: Path, work_id: str) -> dict[str, Any]:
    folder = work_path(root, work_id)
    if not folder.is_dir():
        raise ValueError(f"Task not found: {work_id}")
    path = _task_file(root, work_id)
    if not path.is_file():
        return _infer_legacy(root, work_id)
    try:
        task = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid task metadata in {path}: {exc}") from exc
    if not isinstance(task, dict) or task.get("work_id") != work_id:
        raise ValueError(f"Invalid task metadata: {path}")
    if task.get("status") not in STATUSES:
        raise ValueError(f"Invalid task status in {path}")
    return task


def update_task(
    root: Path,
    work_id: str,
    *,
    status: str | None = None,
    priority: str | None = None,
    title: str | None = None,
    next_action: str | None = None,
    blocked_reason: str | None = None,
) -> dict[str, Any]:
    task = get_task(root, work_id)
    if task.get("legacy"):
        task.pop("legacy", None)
    if status is not None:
        if status not in STATUSES:
            raise ValueError(f"status must be one of: {', '.join(STATUSES)}")
        task["status"] = status
    if priority is not None:
        if priority not in PRIORITIES:
            raise ValueError(f"priority must be one of: {', '.join(PRIORITIES)}")
        task["priority"] = priority
    if title is not None:
        task["title"] = title.strip() or work_id
    if next_action is not None:
        task["next_action"] = next_action.strip()
    if blocked_reason is not None:
        task["blocked_reason"] = blocked_reason.strip() or None
    if task["status"] == "blocked" and not task.get("blocked_reason"):
        raise ValueError("blocked status requires --blocked-reason")
    if task["status"] != "blocked":
        task["blocked_reason"] = None
    task["updated_at"] = _now()
    path = _task_file(root, work_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(task, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    record(root, work_id, "task_updated", task["status"], details={
        "priority": task.get("priority"),
        "next_action": task.get("next_action"),
        "blocked_reason": task.get("blocked_reason"),
    })
    return task


def list_tasks(root: Path, include_closed: bool = False) -> list[dict[str, Any]]:
    base = harness(root)
    folder = base / ("03_work" if (base / "03_work").is_dir() else "work")
    if not folder.is_dir():
        return []
    tasks = []
    for item in folder.iterdir():
        if not item.is_dir():
            continue
        try:
            task = get_task(root, item.name)
        except ValueError:
            continue
        if include_closed or task.get("status") not in {"completed", "cancelled"}:
            tasks.append(task)
    rank = {name: index for index, name in enumerate(("urgent", "high", "normal", "low"))}
    return sorted(tasks, key=lambda x: (rank.get(x.get("priority", "normal"), 2), x.get("updated_at", "")), reverse=False)


def next_task(root: Path, work_id: str | None = None) -> dict[str, Any] | None:
    if work_id:
        task = get_task(root, work_id)
        return None if task.get("status") in {"completed", "cancelled"} else task
    tasks = [item for item in list_tasks(root) if item.get("status") != "blocked"]
    return tasks[0] if tasks else None


def format_task(task: dict[str, Any]) -> str:
    lines = [
        f"{task.get('work_id')} — {task.get('title', task.get('work_id'))}",
        f"상태: {task.get('status')} | 우선순위: {task.get('priority', 'normal')}",
        f"다음 행동: {task.get('next_action') or '미지정'}",
    ]
    if task.get("blocked_reason"):
        lines.append(f"차단 사유: {task['blocked_reason']}")
    if task.get("legacy"):
        lines.append("참고: 기존 작업으로 task.json 없이 산출물에서 상태를 추정함")
    return "\n".join(lines)
