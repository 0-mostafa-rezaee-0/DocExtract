"""Field-level comparison against gold answers, used by tests and eval/run_eval.py."""

from __future__ import annotations

import re
from typing import Any


def _norm(v: Any) -> Any:
    if isinstance(v, bool) or v is None:
        return v
    if isinstance(v, (int, float)):
        return round(float(v), 6)
    if isinstance(v, str):
        return re.sub(r"\s+", " ", v).strip().lower()
    if isinstance(v, list):
        return sorted(_norm(x) for x in v)
    if isinstance(v, dict):
        return {k: _norm(x) for k, x in sorted(v.items())}
    return v


def same(predicted: Any, gold: Any) -> bool:
    return _norm(predicted) == _norm(gold)
