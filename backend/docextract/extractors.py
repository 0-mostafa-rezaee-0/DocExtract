"""Extractors turn a document into {field: Extracted}.

- "rules": offline and deterministic. Reads the header lines and the numbered sections with
  regular expressions. Its confidence drops when a pattern is missing or matches more than once.
- "ollama" / "openai": an LLM asked for JSON that follows the schema, with evidence quotes.
  The model's own confidence is not trusted: the validator recomputes it.
"""

from __future__ import annotations

import json
import re
from typing import Protocol

import httpx

from .config import Settings
from .schemas import FIELDS, Extracted

HEADER = {
    "product_name": "Product name",
    "active_ingredient": "Active ingredient",
    "strength": "Strength",
    "dosage_form": "Dosage form",
    "route": "Route",
    "manufacturer": "Manufacturer",
}
SECTION = re.compile(r"^\d+\s+([A-Z][A-Z /]+)$", re.MULTILINE)
DOSE_PATTERNS = [
    re.compile(r"Do not exceed (\d+(?:\.\d+)?)\s*(mg|g|mcg) in 24 hours"),
    re.compile(r"[Tt]he maximum dose is (\d+(?:\.\d+)?)\s*(mg|g|mcg) per day"),
]
RANGE = re.compile(r"between (-?\d+(?:\.\d+)?)\s*C and (-?\d+(?:\.\d+)?)\s*C")
BELOW = re.compile(r"below (-?\d+(?:\.\d+)?)\s*C")
AT = re.compile(r"\bat (-?\d+(?:\.\d+)?)\s*C")


def sections(text: str) -> dict[str, str]:
    """Map section heading (e.g. 'INDICATIONS AND USAGE') to its body text."""
    marks = list(SECTION.finditer(text))
    out: dict[str, str] = {}
    for i, m in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        out[m.group(1).strip()] = text[m.end() : end].strip()
    return out


def sentences(body: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=\.)\s+|\n", body) if s.strip()]


def parse_amount(raw: str) -> dict | None:
    m = re.match(r"^\s*(\d+(?:\.\d+)?)\s*(mg/mL|mg|g|mcg|%)\s*$", raw)
    return {"value": float(m.group(1)), "unit": m.group(2)} if m else None


class Extractor(Protocol):
    name: str

    def extract(self, text: str) -> dict[str, Extracted]: ...


class RuleExtractor:
    name = "rules"

    def extract(self, text: str) -> dict[str, Extracted]:
        result: dict[str, Extracted] = {}
        for key, label in HEADER.items():
            hits = re.findall(rf"^{label}:\s*(.+)$", text, re.MULTILINE)
            if not hits:
                result[key] = Extracted(value=None, confidence=0.0, issues=["not found"])
                continue
            raw = hits[0].strip()
            value = parse_amount(raw) if key == "strength" else raw
            conf = 0.95 if len(hits) == 1 else 0.5
            if key == "strength" and value is None:
                result[key] = Extracted(value=None, confidence=0.2, evidence=f"{label}: {raw}", issues=["unreadable amount"])
                continue
            result[key] = Extracted(value=value, confidence=conf, evidence=f"{label}: {raw}")

        secs = sections(text)
        ind = [s for s in sentences(secs.get("INDICATIONS AND USAGE", "")) if "indicated for" in s]
        result["indications"] = Extracted(
            value=[s.split("indicated for", 1)[1].strip().rstrip(".") for s in ind],
            confidence=0.9 if ind else 0.0,
            evidence=" ".join(ind),
            issues=[] if ind else ["no indication sentence"],
        )
        contra = [s for s in sentences(secs.get("CONTRAINDICATIONS", "")) if s.startswith("Do not use")]
        result["contraindications"] = Extracted(
            value=[s[len("Do not use") :].strip().rstrip(".") for s in contra],
            confidence=0.9 if contra else 0.6,
            evidence=" ".join(contra),
        )

        dosage = secs.get("DOSAGE AND ADMINISTRATION", "")
        doses = [m for p in DOSE_PATTERNS for m in p.finditer(dosage)]
        if len(doses) == 1:
            m = doses[0]
            result["max_daily_dose"] = Extracted(value={"value": float(m.group(1)), "unit": m.group(2)}, confidence=0.9, evidence=m.group(0))
        elif not doses:
            # No stated limit is a valid answer, but a reader should confirm it.
            result["max_daily_dose"] = Extracted(value=None, confidence=0.7, issues=["no maximum dose stated"])
        else:
            result["max_daily_dose"] = Extracted(value=None, confidence=0.3, evidence=" | ".join(m.group(0) for m in doses), issues=["several maximum doses"])

        storage = secs.get("HOW SUPPLIED / STORAGE", "")
        ranges, below, at = RANGE.findall(storage), BELOW.findall(storage), AT.findall(storage)
        found = len(ranges) + len(below) + len(at)
        if ranges:
            lo, hi = ranges[0]
            value, evidence = {"min": float(lo), "max": float(hi)}, f"between {lo} C and {hi} C"
        elif below:
            value, evidence = {"min": None, "max": float(below[0])}, f"below {below[0]} C"
        elif at:
            value, evidence = {"min": float(at[0]), "max": float(at[0])}, f"at {at[0]} C"
        else:
            value, evidence = None, ""
        result["storage_celsius"] = Extracted(
            value=value,
            confidence=0.0 if not found else (0.9 if found == 1 else 0.4),
            evidence=evidence,
            issues=[] if found == 1 else (["no storage temperature"] if not found else ["several storage statements"]),
        )
        return result


SYSTEM_PROMPT = (
    "Extract a drug label into JSON. Return ONLY one JSON object with these keys: "
    + ", ".join(FIELDS)
    + ". Each key maps to {\"value\": ..., \"evidence\": \"exact quote from the label\"}. "
    "strength and max_daily_dose values are {\"value\": number, \"unit\": string} or null; "
    "storage_celsius is {\"min\": number or null, \"max\": number} or null; indications and "
    "contraindications are lists of short phrases. Use null when the label does not say."
)


class LLMExtractor:
    name = "llm"

    def __init__(self, settings: Settings, client: httpx.Client | None = None) -> None:
        self.settings = settings
        self.client = client or httpx.Client(timeout=settings.timeout_s)

    def chat(self, system: str, user: str) -> str:  # pragma: no cover - overridden
        raise NotImplementedError

    def extract(self, text: str) -> dict[str, Extracted]:
        raw = self.chat(SYSTEM_PROMPT, text)
        return parse_llm_json(raw)


def parse_llm_json(raw: str) -> dict[str, Extracted]:
    start, end = raw.find("{"), raw.rfind("}")
    try:
        data = json.loads(raw[start : end + 1]) if start != -1 else {}
    except json.JSONDecodeError:
        data = {}
    out: dict[str, Extracted] = {}
    for key in FIELDS:
        item = data.get(key)
        if not isinstance(item, dict):
            out[key] = Extracted(value=None, confidence=0.0, issues=["missing from model output"])
            continue
        # Start from a neutral score; the validator raises or lowers it with checks.
        out[key] = Extracted(value=item.get("value"), confidence=0.85, evidence=str(item.get("evidence") or ""))
    return out


class OllamaExtractor(LLMExtractor):
    name = "ollama"

    def chat(self, system: str, user: str) -> str:
        url = (self.settings.base_url or "http://localhost:11434").rstrip("/") + "/api/chat"
        body = {"model": self.settings.model, "stream": False, "format": "json", "options": {"temperature": 0},
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
        r = self.client.post(url, json=body)
        r.raise_for_status()
        return r.json()["message"]["content"]


class OpenAICompatibleExtractor(LLMExtractor):
    name = "openai"

    def chat(self, system: str, user: str) -> str:
        if not self.settings.base_url:
            raise ValueError("DOCEXTRACT_BASE_URL is required for the openai provider")
        headers = {"Authorization": f"Bearer {self.settings.api_key}"} if self.settings.api_key else {}
        body = {"model": self.settings.model, "temperature": 0, "response_format": {"type": "json_object"},
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
        r = self.client.post(self.settings.base_url.rstrip("/") + "/chat/completions", json=body, headers=headers)
        r.raise_for_status()
        return r.json()["choices"][0]["message"]["content"]


def build_extractor(settings: Settings, client: httpx.Client | None = None) -> Extractor:
    provider = settings.provider.lower()
    if provider == "rules":
        return RuleExtractor()
    if provider == "ollama":
        return OllamaExtractor(settings, client)
    if provider == "openai":
        return OpenAICompatibleExtractor(settings, client)
    raise ValueError(f"Unknown DOCEXTRACT_PROVIDER: {settings.provider!r}")
