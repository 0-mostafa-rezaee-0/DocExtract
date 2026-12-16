"""Extract, validate and score one document; keep records and the review audit trail."""

from __future__ import annotations

import json
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from .config import Settings
from .extractors import Extractor
from .schemas import FIELDS, Extracted
from .validator import validate


class Correction(BaseModel):
    field: str
    old: Any = None
    new: Any = None
    reviewer: str
    note: str = ""
    at: str


class Record(BaseModel):
    doc_id: str
    extractor: str
    fields: dict[str, Extracted]
    needs_review: list[str]
    status: str = "needs_review"  # needs_review | approved
    confirmed: list[str] = Field(default_factory=list)
    corrections: list[Correction] = Field(default_factory=list)

    def values(self) -> dict[str, Any]:
        return {k: f.value for k, f in self.fields.items()}

    def open_fields(self) -> list[str]:
        done = set(self.confirmed) | {c.field for c in self.corrections}
        return [f for f in self.needs_review if f not in done]


def list_documents(settings: Settings) -> dict[str, Path]:
    return {p.stem: p for p in sorted(settings.docs_dir.glob("*.txt"))}


def run(doc_id: str, text: str, extractor: Extractor, threshold: float) -> Record:
    fields = validate(extractor.extract(text), text)
    flagged = [k for k in FIELDS if fields[k].confidence < threshold or fields[k].issues]
    status = "needs_review" if flagged else "approved"
    return Record(doc_id=doc_id, extractor=extractor.name, fields=fields, needs_review=flagged, status=status)


class ReviewError(ValueError):
    pass


class Store:
    """Thread-safe record store. With a path, records survive restarts as one JSON file."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = path
        self._lock = threading.Lock()
        self._records: dict[str, Record] = {}
        if path and path.exists():
            raw = json.loads(path.read_text())
            self._records = {k: Record(**v) for k, v in raw.items()}

    def _save(self) -> None:
        if self.path:
            self.path.write_text(json.dumps({k: r.model_dump() for k, r in self._records.items()}, indent=2))

    def put(self, record: Record) -> Record:
        with self._lock:
            self._records[record.doc_id] = record
            self._save()
            return record

    def get(self, doc_id: str) -> Record | None:
        return self._records.get(doc_id)

    def all(self) -> list[Record]:
        return list(self._records.values())

    def review(self, doc_id: str, reviewer: str, corrections: dict[str, Any] | None = None,
               confirm: list[str] | None = None, approve: bool = False, note: str = "") -> Record:
        with self._lock:
            rec = self._records.get(doc_id)
            if rec is None:
                raise KeyError(doc_id)
            if rec.status == "approved" and (corrections or confirm):
                raise ReviewError("record is already approved")
            now = datetime.now(timezone.utc).isoformat(timespec="seconds")
            for key, new in (corrections or {}).items():
                if key not in FIELDS:
                    raise ReviewError(f"unknown field {key!r}")
                old = rec.fields[key].value
                rec.corrections.append(Correction(field=key, old=old, new=new, reviewer=reviewer, note=note, at=now))
                rec.fields[key] = Extracted(value=new, confidence=1.0, evidence="corrected by reviewer")
            for key in confirm or []:
                if key not in FIELDS:
                    raise ReviewError(f"unknown field {key!r}")
                if key not in rec.confirmed:
                    rec.confirmed.append(key)
            if approve:
                if rec.open_fields():
                    raise ReviewError("fields still need review: " + ", ".join(rec.open_fields()))
                rec.status = "approved"
            self._save()
            return rec
