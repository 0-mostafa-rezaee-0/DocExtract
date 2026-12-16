from docextract.config import REPO_ROOT
from docextract.extractors import RuleExtractor
from docextract.schemas import Extracted
from docextract.validator import validate

TEXT = (REPO_ROOT / "data" / "labels" / "aurelix.txt").read_text()


def fields():
    return RuleExtractor().extract(TEXT)


def test_clean_record_has_no_issues():
    out = validate(fields(), TEXT)
    assert all(not f.issues for f in out.values())


def test_invented_evidence_is_flagged():
    f = fields()
    f["strength"] = Extracted(value={"value": 500, "unit": "mg"}, confidence=0.99, evidence="Strength: 500 mg")
    out = validate(f, TEXT)
    assert "evidence not found in document" in out["strength"].issues
    assert out["strength"].confidence <= 0.2


def test_unknown_unit_and_negative_amount():
    f = fields()
    f["strength"] = Extracted(value={"value": -1, "unit": "spoons"}, confidence=0.9)
    out = validate(f, TEXT)
    assert any("unknown unit" in i for i in out["strength"].issues)
    assert "amount must be a positive number" in out["strength"].issues


def test_storage_range_order():
    f = fields()
    f["storage_celsius"] = Extracted(value={"min": 30, "max": 2}, confidence=0.9)
    assert "storage minimum is above maximum" in validate(f, TEXT)["storage_celsius"].issues


def test_daily_dose_below_strength():
    f = fields()
    f["max_daily_dose"] = Extracted(value={"value": 0.1, "unit": "g"}, confidence=0.9)
    assert validate(f, TEXT)["max_daily_dose"].issues


def test_unexpected_route_and_schema_errors():
    f = fields()
    f["route"] = Extracted(value="by owl", confidence=0.9)
    f["indications"] = Extracted(value=[], confidence=0.9)
    out = validate(f, TEXT)
    assert out["route"].confidence <= 0.5
    assert any(i.startswith("schema:") for i in out["indications"].issues)
