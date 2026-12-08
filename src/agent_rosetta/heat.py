"""Layer 2 optional signal: scalar failure heat tracking (.rosetta/heat.json)."""
from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path
from typing import Any

from .core import read_json, rosetta_dir, utc_now, write_json

HEAT_FILE = "heat.json"
DEFAULT_THRESHOLD = 3.0
DEFAULT_DECAY = 0.8
MIN_HEAT = 0.1
FAILURE_WEIGHTS: dict[str, float] = {
    "segfault": 1.5,
    "indictment": 1.5,
    "test_fail": 1.0,
}


def heat_path(root: Path) -> Path:
    return rosetta_dir(root) / HEAT_FILE


def default_heat_data() -> dict[str, Any]:
    return {
        "schema_version": "1.0",
        "threshold": DEFAULT_THRESHOLD,
        "decay_factor": DEFAULT_DECAY,
        "symbols": {},
    }


def load_heat(root: Path) -> dict[str, Any]:
    path = heat_path(root)
    if not path.is_file():
        return default_heat_data()
    data = read_json(path)
    data.setdefault("schema_version", "1.0")
    data.setdefault("threshold", DEFAULT_THRESHOLD)
    data.setdefault("decay_factor", DEFAULT_DECAY)
    if not isinstance(data.get("symbols"), dict):
        data["symbols"] = {}
    return data


def save_heat(root: Path, data: dict[str, Any]) -> Path:
    path = heat_path(root)
    write_json(path, data)
    return path


def bump_heat(root: Path, symbol: str, kind: str) -> dict[str, Any]:
    if kind not in FAILURE_WEIGHTS:
        raise ValueError(f"Unsupported heat failure kind {kind!r}; choose from: {', '.join(sorted(FAILURE_WEIGHTS))}")
    symbol = symbol.strip()
    if not symbol:
        raise ValueError("symbol must be non-empty")
    data = load_heat(root)
    entry = data["symbols"].setdefault(
        symbol,
        {
            "heat": 0.0,
            "segfaults": 0,
            "indictments": 0,
            "test_failures": 0,
            "passes": 0,
            "updated_at": utc_now(),
        },
    )
    entry["heat"] = round(float(entry.get("heat", 0.0)) + FAILURE_WEIGHTS[kind], 2)
    counter_key = {"segfault": "segfaults", "indictment": "indictments", "test_fail": "test_failures"}[kind]
    entry[counter_key] = int(entry.get(counter_key, 0)) + 1
    entry["updated_at"] = utc_now()
    save_heat(root, data)
    return entry


def decay_heat(root: Path, symbols: Iterable[str]) -> dict[str, float]:
    data = load_heat(root)
    factor = float(data.get("decay_factor", DEFAULT_DECAY))
    updated: dict[str, float] = {}
    changed = False
    for symbol in symbols:
        entry = data["symbols"].get(symbol)
        if not entry:
            continue
        next_val = round(float(entry.get("heat", 0.0)) * factor, 2)
        if next_val < MIN_HEAT:
            next_val = 0.0
        entry["heat"] = next_val
        entry["passes"] = int(entry.get("passes", 0)) + 1
        entry["updated_at"] = utc_now()
        updated[symbol] = next_val
        changed = True
    if changed:
        save_heat(root, data)
    return updated


def hot_symbols(root: Path, symbols: Iterable[str] | None = None) -> dict[str, float]:
    data = load_heat(root)
    threshold = float(data.get("threshold", DEFAULT_THRESHOLD))
    target = set(symbols) if symbols is not None else set(data["symbols"].keys())
    alerts: dict[str, float] = {}
    for symbol in sorted(target):
        entry = data["symbols"].get(symbol)
        if not entry:
            continue
        score = float(entry.get("heat", 0.0))
        if score >= threshold:
            alerts[symbol] = score
    return alerts
