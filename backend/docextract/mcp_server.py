"""MCP server: lets other agents (Claude Desktop, IDE agents, any MCP client) use DocExtract as tools.

Tools
- list_documents()                                   -> sample documents and their review status
- extract_document(doc_id, text="")                  -> extracted fields, confidence, issues, what needs review
- review_document(doc_id, reviewer, corrections, confirm, approve, note)
                                                     -> confirm or correct flagged fields, then approve

The review rule still applies to agents: approval is refused while a flagged field is open, so the
calling agent has to show those fields to its user and record their decision.

Run over stdio:
    python -m docextract.mcp_server
"""

# No "from __future__ import annotations" here: FastMCP reads real type objects from the signatures.
from typing import Any

from mcp.server.fastmcp import FastMCP

from .config import get_settings
from .extractors import build_extractor
from .pipeline import Record, Store, list_documents, run

mcp = FastMCP("docextract", instructions="Extract drug-label fields to JSON, with checks and human review.")
settings = get_settings()
store = Store()
pasted: dict[str, str] = {}


def _summary(rec: Record) -> dict[str, Any]:
    return {
        "doc_id": rec.doc_id,
        "status": rec.status,
        "fields": {k: {"value": f.value, "confidence": f.confidence, "issues": f.issues} for k, f in rec.fields.items()},
        "needs_review": rec.needs_review,
        "open_fields": rec.open_fields(),
        "corrections": [c.model_dump() for c in rec.corrections],
    }


@mcp.tool(name="list_documents")
def list_documents_tool() -> list[dict[str, Any]]:
    """List the available documents and whether each is extracted, waiting for review or approved."""
    ids = [*list_documents(settings), *pasted]
    return [{"doc_id": d, "status": (store.get(d).status if store.get(d) else "not_extracted")} for d in ids]


@mcp.tool()
def extract_document(doc_id: str, text: str = "") -> dict[str, Any]:
    """Extract and validate a document. Pass text to extract your own label under the given doc_id."""
    if text:
        pasted[doc_id] = text
    elif doc_id not in pasted:
        path = list_documents(settings).get(doc_id)
        if path is None:
            raise ValueError(f"unknown document {doc_id!r}")
        text = path.read_text()
    source = text or pasted[doc_id]
    rec = run(doc_id, source, build_extractor(settings), settings.review_threshold)
    return _summary(store.put(rec))


@mcp.tool()
def review_document(
    doc_id: str,
    reviewer: str,
    corrections: dict[str, Any] | None = None,
    confirm: list[str] | None = None,
    approve: bool = False,
    note: str = "",
) -> dict[str, Any]:
    """Confirm or correct flagged fields and optionally approve. Approval fails while fields are open."""
    return _summary(store.review(doc_id, reviewer, corrections or {}, confirm or [], approve, note))


if __name__ == "__main__":
    mcp.run()
