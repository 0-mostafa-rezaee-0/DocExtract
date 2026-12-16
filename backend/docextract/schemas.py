"""The target JSON schema. Every field carries its value, a confidence and the evidence text."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

FIELDS = [
    "product_name",
    "active_ingredient",
    "strength",
    "dosage_form",
    "route",
    "manufacturer",
    "indications",
    "contraindications",
    "max_daily_dose",
    "storage_celsius",
]


class Amount(BaseModel):
    value: float
    unit: str


class TempRange(BaseModel):
    min: float | None = None
    max: float


class Extracted(BaseModel):
    """One extracted field: the value, how sure the extractor is, and the text it came from."""

    value: Any = None
    confidence: float = Field(ge=0.0, le=1.0)
    evidence: str = ""
    issues: list[str] = Field(default_factory=list)


class DrugLabel(BaseModel):
    """Typed view of a finished record, used to validate values (not confidences)."""

    product_name: str = Field(min_length=1)
    active_ingredient: str = Field(min_length=1)
    strength: Amount
    dosage_form: str
    route: str
    manufacturer: str
    indications: list[str] = Field(min_length=1)
    contraindications: list[str] = Field(default_factory=list)
    max_daily_dose: Amount | None = None
    storage_celsius: TempRange | None = None
