"""Layer 1 -> Layer 2 Verdict (5-line judgment) parser and validator."""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

PIPE_LINE_RE = re.compile(
    r"^(?P<indent>\s*)-\s+step:\s*(?P<step>.+?)\s*\|\s*symbol:\s*(?P<symbol>.+?)\s*\|\s*perm:\s*(?P<perm>.+?)\s*$"
)
MAX_RECOMMENDED_LINES = 20


@dataclass(frozen=True)
class CausalStep:
    step: str
    symbol: str
    perm: str
    mode: str  # "W" or "R"
    call_required: bool


@dataclass(frozen=True)
class Verdict:
    task: str
    premises: list[str]
    causal_chain: list[CausalStep]
    keep_invariants: list[str]
    warnings: list[str]

    @property
    def writable_symbols(self) -> list[str]:
        seen: list[str] = []
        for item in self.causal_chain:
            if item.mode == "W" and item.symbol not in seen:
                seen.append(item.symbol)
        return seen

    @property
    def readable_symbols(self) -> list[str]:
        seen: list[str] = []
        for item in self.causal_chain:
            if item.mode == "R" and item.symbol not in seen:
                seen.append(item.symbol)
        return seen

    @property
    def required_calls(self) -> list[str]:
        seen: list[str] = []
        for item in self.causal_chain:
            if item.call_required and item.symbol not in seen:
                seen.append(item.symbol)
        return seen

    def to_dict(self) -> dict[str, Any]:
        return {
            "task": self.task,
            "premises": list(self.premises),
            "causal_chain": [
                {
                    "step": item.step,
                    "symbol": item.symbol,
                    "perm": item.perm,
                    "mode": item.mode,
                    "call_required": item.call_required,
                }
                for item in self.causal_chain
            ],
            "keep_invariants": list(self.keep_invariants),
        }


def _strip_quotes(raw: str) -> str:
    text = raw.strip()
    if len(text) >= 2 and text[0] == text[-1] and text[0] in {"'", '"'}:
        return text[1:-1]
    return text


def _yaml_quote(text: str) -> str:
    escaped = text.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def _preprocess_verdict_yaml(raw_text: str) -> str:
    """Support both standard YAML dicts and compact pipe syntax in causal_chain."""
    out: list[str] = []
    for line in raw_text.splitlines():
        match = PIPE_LINE_RE.match(line)
        if match:
            indent = match.group("indent")
            step = _strip_quotes(match.group("step"))
            symbol = _strip_quotes(match.group("symbol"))
            perm = _strip_quotes(match.group("perm"))
            out.append(f"{indent}- step: {_yaml_quote(step)}")
            out.append(f"{indent}  symbol: {_yaml_quote(symbol)}")
            out.append(f"{indent}  perm: {_yaml_quote(perm)}")
        else:
            out.append(line)
    return "\n".join(out) + ("\n" if raw_text.endswith("\n") else "")


def _parse_perm(raw_perm: str) -> tuple[str, bool]:
    cleaned = raw_perm.strip()
    upper = cleaned.upper()
    if upper == "W" or upper.startswith("W ") or upper.startswith("W("):
        mode = "W"
    elif upper == "R" or upper.startswith("R ") or upper.startswith("R("):
        mode = "R"
    else:
        raise ValueError(f"Unsupported causal_chain perm {raw_perm!r}; expected 'W' or 'R' (e.g. 'R (call required)')")
    call_required = "call required" in cleaned.lower()
    return mode, call_required


def _parse_chain_item(raw: Any, index: int) -> CausalStep:
    if isinstance(raw, str):
        parts = [part.strip() for part in raw.split("|")]
        if len(parts) != 3:
            raise ValueError(f"causal_chain[{index}] string must have 3 pipe-separated fields (step | symbol | perm)")
        step = _strip_quotes(re.sub(r"^step:\s*", "", parts[0], flags=re.IGNORECASE))
        symbol = _strip_quotes(re.sub(r"^symbol:\s*", "", parts[1], flags=re.IGNORECASE))
        perm = _strip_quotes(re.sub(r"^perm:\s*", "", parts[2], flags=re.IGNORECASE))
    elif isinstance(raw, dict):
        step = str(raw.get("step", "")).strip()
        symbol = str(raw.get("symbol", "")).strip()
        perm = str(raw.get("perm", "")).strip()
    else:
        raise ValueError(f"causal_chain[{index}] must be a mapping or pipe-delimited string")

    if not step:
        raise ValueError(f"causal_chain[{index}]: 'step' must be non-empty")
    if not symbol:
        raise ValueError(f"causal_chain[{index}]: 'symbol' must be non-empty")
    mode, call_required = _parse_perm(perm)
    return CausalStep(step=step, symbol=symbol, perm=perm, mode=mode, call_required=call_required)


def parse_verdict_text(raw_text: str) -> Verdict:
    processed = _preprocess_verdict_yaml(raw_text)
    try:
        data = yaml.safe_load(processed)
    except yaml.YAMLError as exc:
        raise ValueError(f"Invalid verdict YAML: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError("verdict.yaml must be a YAML mapping")

    task = data.get("task")
    if not isinstance(task, str) or not task.strip():
        raise ValueError("verdict.yaml: 'task' must be a non-empty string")

    premises_raw = data.get("premises")
    if not isinstance(premises_raw, list) or not premises_raw or any(
        not isinstance(item, str) or not item.strip() for item in premises_raw
    ):
        raise ValueError("verdict.yaml: 'premises' must be a non-empty list of confirmed premises")
    premises = [item.strip() for item in premises_raw]

    chain_raw = data.get("causal_chain")
    if not isinstance(chain_raw, list) or not chain_raw:
        raise ValueError("verdict.yaml: 'causal_chain' must be a non-empty list")
    causal_chain = [_parse_chain_item(item, idx) for idx, item in enumerate(chain_raw)]

    keep_raw = data.get("keep_invariants", [])
    if keep_raw is None:
        keep_raw = []
    if not isinstance(keep_raw, list) or any(not isinstance(item, str) for item in keep_raw):
        raise ValueError("verdict.yaml: 'keep_invariants' must be a list of strings")
    keep_invariants = [item.strip() for item in keep_raw if item.strip()]

    warnings: list[str] = []
    non_empty_lines = [line for line in raw_text.splitlines() if line.strip() and not line.strip().startswith("#")]
    if len(non_empty_lines) > MAX_RECOMMENDED_LINES:
        warnings.append(
            f"verdict.yaml has {len(non_empty_lines)} non-empty lines (recommended <= {MAX_RECOMMENDED_LINES}); "
            "keep verdicts concise to avoid prompt bloat"
        )
    if not any(item.mode == "W" for item in causal_chain):
        warnings.append("No 'perm: W' symbol declared in causal_chain; all existing symbols remain PROT_READ")

    return Verdict(
        task=task.strip(),
        premises=premises,
        causal_chain=causal_chain,
        keep_invariants=keep_invariants,
        warnings=warnings,
    )


def load_verdict(path: Path) -> Verdict:
    if not path.is_file():
        raise ValueError(f"Verdict file not found: {path}")
    return parse_verdict_text(path.read_text(encoding="utf-8"))
