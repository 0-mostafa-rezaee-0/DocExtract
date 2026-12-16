from fastapi.testclient import TestClient

from docextract import api
from docextract.pipeline import Store


def client():
    api.store = Store()
    api.pasted.clear()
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


def test_paste_your_own_document():
    c = client()
    text = (
        "Product name: Testamol\nActive ingredient: examplol\nStrength: 10 mg\nDosage form: tablet\n"
        "Route: oral\nManufacturer: Demo Co\n\n1 INDICATIONS AND USAGE\nTestamol is indicated for demo pain.\n\n"
        "2 DOSAGE AND ADMINISTRATION\nDo not exceed 40 mg in 24 hours.\n\n3 CONTRAINDICATIONS\nDo not use in children.\n\n"
        "4 HOW SUPPLIED / STORAGE\nStore below 30 C.\n"
    )
    rec = c.post("/documents", json={"name": "Testamol", "text": text}).json()
    assert rec["doc_id"] == "pasted-testamol" and rec["status"] == "approved"
    assert rec["fields"]["max_daily_dose"]["value"] == {"value": 40.0, "unit": "mg"}
    assert any(d["doc_id"] == "pasted-testamol" for d in c.get("/documents").json())
    assert c.post("/documents", json={"name": "bad name!", "text": text}).status_code == 422
