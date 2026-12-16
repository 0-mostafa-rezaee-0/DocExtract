import json

import httpx
import pytest

from docextract.config import REPO_ROOT, Settings
from docextract.extractors import (OllamaExtractor, OpenAICompatibleExtractor, RuleExtractor,
                                   build_extractor, parse_llm_json, sections)

AURELIX = (REPO_ROOT / "data" / "labels" / "aurelix.txt").read_text()


def test_sections_found():
    assert set(sections(AURELIX)) == {"INDICATIONS AND USAGE", "DOSAGE AND ADMINISTRATION",
                                      "CONTRAINDICATIONS", "HOW SUPPLIED / STORAGE"}


def test_rules_read_header_and_sections():
    out = RuleExtractor().extract(AURELIX)
    assert out["product_name"].value == "Aurelix"
    assert out["strength"].value == {"value": 250.0, "unit": "mg"}
    assert out["max_daily_dose"].value == {"value": 1000.0, "unit": "mg"}
    assert out["storage_celsius"].value == {"min": 20.0, "max": 25.0}
    assert len(out["indications"].value) == 2
    assert len(out["contraindications"].value) == 2


def test_rules_missing_header_has_zero_confidence():
    out = RuleExtractor().extract(AURELIX.replace("Manufacturer: Northwind Example Pharma\n", ""))
    assert out["manufacturer"].value is None
    assert out["manufacturer"].confidence == 0.0


def test_rules_duplicate_header_lowers_confidence():
    out = RuleExtractor().extract(AURELIX.replace("Route: oral", "Route: oral\nRoute: topical"))
    assert out["route"].confidence == 0.5


def test_parse_llm_json_handles_prose_and_missing_keys():
    raw = 'Sure! {"product_name": {"value": "Aurelix", "evidence": "Product name: Aurelix"}} done'
    out = parse_llm_json(raw)
    assert out["product_name"].value == "Aurelix"
    assert out["route"].confidence == 0.0
    assert parse_llm_json("not json")["route"].issues == ["missing from model output"]


def _payload():
    return json.dumps({"product_name": {"value": "Aurelix", "evidence": "Product name: Aurelix"}})


def test_ollama_request_shape():
    seen = {}

    def handler(request):
        seen["url"] = str(request.url)
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json={"message": {"content": _payload()}})

    ex = OllamaExtractor(Settings(provider="ollama"), httpx.Client(transport=httpx.MockTransport(handler)))
    assert ex.extract(AURELIX)["product_name"].value == "Aurelix"
    assert seen["url"].endswith("/api/chat") and seen["body"]["format"] == "json"


def test_openai_request_uses_bearer_and_json_mode():
    seen = {}

    def handler(request):
        seen["auth"] = request.headers.get("authorization")
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json={"choices": [{"message": {"content": _payload()}}]})

    s = Settings(provider="openai", base_url="http://llm.test/v1", api_key="k")
    ex = OpenAICompatibleExtractor(s, httpx.Client(transport=httpx.MockTransport(handler)))
    assert ex.extract(AURELIX)["product_name"].value == "Aurelix"
    assert seen["auth"] == "Bearer k" and seen["body"]["response_format"] == {"type": "json_object"}


def test_openai_needs_base_url():
    with pytest.raises(ValueError):
        OpenAICompatibleExtractor(Settings(provider="openai", base_url="")).extract(AURELIX)


def test_unknown_provider():
    with pytest.raises(ValueError):
        build_extractor(Settings(provider="nope"))
