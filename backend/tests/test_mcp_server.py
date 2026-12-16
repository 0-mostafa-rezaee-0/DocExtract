import asyncio

import pytest

from docextract import mcp_server
from docextract.pipeline import ReviewError, Store


@pytest.fixture(autouse=True)
def fresh_store():
    mcp_server.store = Store()
    mcp_server.pasted.clear()


def test_tools_are_listed():
    tools = asyncio.run(mcp_server.mcp.list_tools())
    assert {t.name for t in tools} == {"list_documents", "extract_document", "review_document"}


def test_extract_review_round_trip():
    out = mcp_server.extract_document("dermaquell")
    assert out["status"] == "needs_review" and out["open_fields"] == ["max_daily_dose"]
    with pytest.raises(ReviewError):
        mcp_server.review_document("dermaquell", "agent-user", approve=True)
    done = mcp_server.review_document("dermaquell", "agent-user", confirm=["max_daily_dose"], approve=True)
    assert done["status"] == "approved"


def test_extract_own_text_and_unknown_document():
    text = mcp_server.list_documents(mcp_server.settings)["elvantra"].read_text()
    out = mcp_server.extract_document("my-copy", text=text)
    assert out["status"] == "approved"
    assert any(d["doc_id"] == "my-copy" for d in mcp_server.list_documents_tool())
    with pytest.raises(ValueError):
        mcp_server.extract_document("nope")


def test_call_through_mcp_protocol_layer():
    result = asyncio.run(mcp_server.mcp.call_tool("extract_document", {"doc_id": "aurelix"}))
    assert "approved" in str(result)
