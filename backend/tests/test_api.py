from fastapi.testclient import TestClient

from docextract import api
from docextract.pipeline import Store


def client():
    api.store = Store()
    return TestClient(api.app)


def test_health_and_list():
    c = client()
    assert c.get("/health").json()["documents"] == 6
    docs = c.get("/documents").json()
    assert {d["status"] for d in docs} == {"not_extracted"}


def test_extract_review_export_flow():
    c = client()
    rec = c.post("/documents/dermaquell/extract").json()
    assert rec["status"] == "needs_review" and rec["needs_review"] == ["max_daily_dose"]
    assert c.get("/export").json() == []
    bad = c.post("/documents/dermaquell/review", json={"reviewer": "m", "approve": True})
    assert bad.status_code == 409
    ok = c.post("/documents/dermaquell/review",
                json={"reviewer": "m", "confirm": ["max_daily_dose"], "approve": True})
    assert ok.json()["status"] == "approved"
    exported = c.get("/export").json()
    assert exported[0]["doc_id"] == "dermaquell" and exported[0]["route"] == "topical"


def test_errors():
    c = client()
    assert c.post("/documents/nope/extract").status_code == 404
    assert c.get("/documents/aurelix/record").status_code == 404
    assert c.post("/documents/aurelix/review", json={"reviewer": "m"}).status_code == 404
    assert c.post("/documents/aurelix/review", json={"reviewer": ""}).status_code == 422
    assert "Aurelix" in c.get("/documents/aurelix/text").json()["text"]
