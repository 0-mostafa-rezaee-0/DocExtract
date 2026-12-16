"""Checks every extracted field and lowers its confidence when a check fails.

Checks are explainable, and each failure is written to the field's `issues`:
- evidence must be text that really appears in the document (catches invented values)
- units must be known; numbers must be positive; storage min <= max
- the maximum daily dose must be at least one unit of strength when units are comparable
- the whole record must parse into the typed DrugLabel schema
"""

from __future__ import annotations

import re

from pydantic import ValidationError

from .schemas import FIELDS, DrugLabel, Extracted

UNITS = {"mg", "g", "mcg", "mg/mL", "%"}
ROUTES = {"oral", "topical", "intravenous", "intramuscular", "subcutaneous", "inhalation", "ophthalmic", "nasal"}
TO_MG = {"mg": 1.0, "g": 1000.0, "mcg": 0.001}


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().lower()


def _flag(field: Extracted, issue: str, cap: float) -> None:
    field.issues.append(issue)
    field.confidence = min(field.confidence, cap)


def validate(fields: dict[str, Extracted], document: str) -> dict[str, Extracted]:
    doc = _norm(document)
    for key in FIELDS:
        fields.setdefault(key, Extracted(value=None, confidence=0.0, issues=["missing"]))
    for key, f in fields.items():
        if f.evidence and any(_norm(part) not in doc for part in f.evidence.split(" | ")):
            _flag(f, "evidence not found in document", 0.2)

    s, d, st, route = fields["strength"], fields["max_daily_dose"], fields["storage_celsius"], fields["route"]
    for amount_field in (s, d):
        v = amount_field.value
        if isinstance(v, dict):
            if v.get("unit") not in UNITS:
                _flag(amount_field, f"unknown unit {v.get('unit')!r}", 0.3)
            if not isinstance(v.get("value"), (int, float)) or v["value"] <= 0:
                _flag(amount_field, "amount must be a positive number", 0.2)
    if isinstance(route.value, str) and route.value.lower() not in ROUTES:
        _flag(route, f"unexpected route {route.value!r}", 0.5)
    if isinstance(st.value, dict) and st.value.get("min") is not None and st.value.get("max") is not None:
        if st.value["min"] > st.value["max"]:
            _flag(st, "storage minimum is above maximum", 0.2)
    if isinstance(s.value, dict) and isinstance(d.value, dict):
        su, du = s.value.get("unit"), d.value.get("unit")
        if su in TO_MG and du in TO_MG and d.value["value"] * TO_MG[du] < s.value["value"] * TO_MG[su]:
            _flag(d, "maximum daily dose is below a single unit's strength", 0.3)

    try:
        DrugLabel(**{k: f.value for k, f in fields.items()})
    except ValidationError as err:
        for e in err.errors():
            key = str(e["loc"][0])
            if key in fields:
                _flag(fields[key], f"schema: {e['msg']}", 0.2)
    return fields
