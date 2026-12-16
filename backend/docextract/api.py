"""HTTP API: list documents, extract one, review it, export approved JSON."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .config import get_settings
from .extractors import build_extractor
from .pipeline import Record, ReviewError, Store, list_documents, run

settings = get_settings()
store_path = os.getenv("DOCEXTRACT_STORE")
store = Store(Path(store_path) if store_path else None)
app = FastAPI(title="DocExtract", version="0.1.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


class TextIn(BaseModel):
    name: str = Field(min_length=1, max_length=40, pattern=r"^[A-Za-z0-9_-]+$")
    text: str = Field(min_length=20, max_length=20000)


class ReviewIn(BaseModel):
    reviewer: str = Field(min_length=1)
    corrections: dict[str, Any] = Field(default_factory=dict)
    confirm: list[str] = Field(default_factory=list)
    approve: bool = False
    note: str = ""


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "documents": len(list_documents(settings)), "provider": settings.provider}


pasted: dict[str, str] = {}


@app.get("/documents")
def documents() -> list[dict]:
    out = []
    for doc_id in [*list_documents(settings), *pasted]:
        rec = store.get(doc_id)
        out.append({"doc_id": doc_id, "status": rec.status if rec else "not_extracted",
                    "open_fields": rec.open_fields() if rec else []})
    return out


@app.get("/documents/{doc_id}/text")
def document_text(doc_id: str) -> dict:
    return {"doc_id": doc_id, "text": _text(doc_id)}


def _text(doc_id: str) -> str:
    if doc_id in pasted:
        return pasted[doc_id]
    path = list_documents(settings).get(doc_id)
    if not path:
        raise HTTPException(404, "unknown document")
    return path.read_text()


@app.post("/documents/{doc_id}/extract", response_model=Record)
def extract(doc_id: str) -> Record:
    text = _text(doc_id)
    try:
        record = run(doc_id, text, build_extractor(settings), settings.review_threshold)
    except Exception as err:  # model or network failure
        raise HTTPException(502, f"extractor failed: {err}") from err
    return store.put(record)


@app.post("/documents", response_model=Record)
def add_document(body: TextIn) -> Record:
    """Paste your own label text. It is kept in memory only, under the id pasted-<name>."""
    doc_id = f"pasted-{body.name.lower()}"
    pasted[doc_id] = body.text
    return extract(doc_id)


@app.get("/documents/{doc_id}/record", response_model=Record)
def get_record(doc_id: str) -> Record:
    rec = store.get(doc_id)
    if not rec:
        raise HTTPException(404, "not extracted yet")
    return rec


@app.post("/documents/{doc_id}/review", response_model=Record)
def review(doc_id: str, body: ReviewIn) -> Record:
    try:
        return store.review(doc_id, body.reviewer, body.corrections, body.confirm, body.approve, body.note)
    except KeyError:
        raise HTTPException(404, "not extracted yet")
    except ReviewError as err:
        raise HTTPException(409, str(err))


@app.get("/export")
def export() -> list[dict]:
    """Approved records only, as plain JSON values."""
    return [{"doc_id": r.doc_id, **r.values()} for r in store.all() if r.status == "approved"]
