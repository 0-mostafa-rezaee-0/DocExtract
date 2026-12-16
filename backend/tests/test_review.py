import pytest

from docextract.config import REPO_ROOT
from docextract.extractors import RuleExtractor
from docextract.pipeline import ReviewError, Store, run


def record(doc="dermaquell"):
    text = (REPO_ROOT / "data" / "labels" / f"{doc}.txt").read_text()
    return run(doc, text, RuleExtractor(), 0.8)


def test_clean_document_is_auto_approved():
    assert record("aurelix").status == "approved"


def test_approve_is_blocked_until_flagged_fields_are_handled():
    store = Store()
    store.put(record())
    with pytest.raises(ReviewError):
        store.review("dermaquell", "mostafa", approve=True)
    rec = store.review("dermaquell", "mostafa", confirm=["max_daily_dose"], approve=True)
    assert rec.status == "approved"


def test_correction_is_audited():
    store = Store()
    store.put(record("fenomir"))
    rec = store.review("fenomir", "mostafa", corrections={"storage_celsius": {"min": 15, "max": 30}},
                       note="room temperature with allowed range", approve=True)
    c = rec.corrections[0]
    assert (c.field, c.reviewer, c.new) == ("storage_celsius", "mostafa", {"min": 15, "max": 30})
    assert rec.fields["storage_celsius"].confidence == 1.0
    assert rec.status == "approved"


def test_unknown_field_and_edit_after_approval():
    store = Store()
    store.put(record("aurelix"))
    with pytest.raises(ReviewError):
        store.review("aurelix", "m", corrections={"route": "topical"})
    store.put(record())
    with pytest.raises(ReviewError):
        store.review("dermaquell", "m", confirm=["colour"])


def test_store_survives_restart(tmp_path):
    path = tmp_path / "records.json"
    Store(path).put(record())
    Store(path).review("dermaquell", "m", confirm=["max_daily_dose"], approve=True)
    assert Store(path).get("dermaquell").status == "approved"
