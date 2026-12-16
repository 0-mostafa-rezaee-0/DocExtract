"""Field-level evaluation of DocExtract against the gold answers in data/gold.

Two parts:
1. Clean run: extract every sample label and compare each field with gold.
2. Error injection: for each label, plant one wrong value (with made-up evidence, a bad unit,
   or an impossible range) and check that validation sends it to human review.

The key number is silent errors: fields that are wrong AND were not sent to review.
Writes eval/results/latest.json and eval/results/report.md. Exit code 1 if a gate fails.
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from docextract.config import get_settings  # noqa: E402
from docextract.extractors import RuleExtractor  # noqa: E402
from docextract.pipeline import list_documents, run  # noqa: E402
from docextract.schemas import FIELDS, Extracted  # noqa: E402
from docextract.scoring import same  # noqa: E402
from docextract.validator import validate  # noqa: E402

GATES = {"field_accuracy": 0.95, "silent_error_rate": 0.0, "injected_caught": 1.0}

INJECTIONS = [
    ("strength", lambda v: {"value": v["value"] * 10, "unit": v["unit"]}, "Strength: 9999 mg", "invented evidence"),
    ("strength", lambda v: {"value": v["value"], "unit": "tablespoons"}, None, "unknown unit"),
    ("storage_celsius", lambda v: {"min": 40, "max": 10}, None, "min above max"),
    ("product_name", lambda v: "", None, "empty name"),
]


def evaluate() -> dict:
    settings = get_settings()
    docs = list_documents(settings)
    total = correct = silent = flagged_fields = 0
    per_doc = []
    for doc_id, path in docs.items():
        gold = json.loads((ROOT / "data" / "gold" / f"{doc_id}.json").read_text())
        rec = run(doc_id, path.read_text(), RuleExtractor(), settings.review_threshold)
        wrong = [k for k in FIELDS if not same(rec.fields[k].value, gold[k])]
        missed = [k for k in wrong if k not in rec.needs_review]
        total += len(FIELDS)
        correct += len(FIELDS) - len(wrong)
        silent += len(missed)
        flagged_fields += len(rec.needs_review)
        per_doc.append({"doc_id": doc_id, "status": rec.status, "needs_review": rec.needs_review,
                        "wrong": wrong, "silent_errors": missed})

    caught = tried = 0
    injected = []
    for doc_id, path in docs.items():
        text = path.read_text()
        clean = RuleExtractor().extract(text)
        for field, change, evidence, label in INJECTIONS:
            fields = copy.deepcopy(clean)
            old = fields[field]
            fields[field] = Extracted(value=change(old.value), confidence=0.95, evidence=evidence or old.evidence)
            out = validate(fields, text)
            hit = out[field].confidence < settings.review_threshold or bool(out[field].issues)
            tried += 1
            caught += hit
            injected.append({"doc_id": doc_id, "field": field, "kind": label, "caught": hit, "issues": out[field].issues})

    return {
        "documents": len(docs),
        "fields": total,
        "field_accuracy": round(correct / total, 4),
        "silent_errors": silent,
        "silent_error_rate": round(silent / total, 4),
        "review_rate": round(flagged_fields / total, 4),
        "auto_approved_docs": sum(d["status"] == "approved" for d in per_doc),
        "injected_tried": tried,
        "injected_caught": round(caught / tried, 4),
        "per_doc": per_doc,
        "injections": injected,
    }


def check_gates(m: dict) -> list[str]:
    fails = []
    if m["field_accuracy"] < GATES["field_accuracy"]:
        fails.append(f"field_accuracy {m['field_accuracy']} < {GATES['field_accuracy']}")
    if m["silent_error_rate"] > GATES["silent_error_rate"]:
        fails.append(f"silent_error_rate {m['silent_error_rate']} > {GATES['silent_error_rate']}")
    if m["injected_caught"] < GATES["injected_caught"]:
        fails.append(f"injected_caught {m['injected_caught']} < {GATES['injected_caught']}")
    return fails


def report(m: dict, fails: list[str]) -> str:
    lines = [
        "# DocExtract evaluation", "",
        "| Metric | Value | Gate |", "|---|---|---|",
        f"| Field accuracy | {m['field_accuracy']:.1%} | >= {GATES['field_accuracy']:.0%} |",
        f"| Silent errors (wrong and not sent to review) | {m['silent_errors']} | 0 |",
        f"| Fields sent to review | {m['review_rate']:.1%} | - |",
        f"| Documents auto-approved | {m['auto_approved_docs']} of {m['documents']} | - |",
        f"| Planted errors caught by validation | {m['injected_caught']:.0%} of {m['injected_tried']} | 100% |",
        "", "| Document | Status | Sent to review |", "|---|---|---|",
    ]
    lines += [f"| {d['doc_id']} | {d['status']} | {', '.join(d['needs_review']) or '-'} |" for d in m["per_doc"]]
    lines += ["", "Result: " + ("PASS" if not fails else "FAIL: " + "; ".join(fails))]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    metrics = evaluate()
    failures = check_gates(metrics)
    out = ROOT / "eval" / "results"
    out.mkdir(parents=True, exist_ok=True)
    (out / "latest.json").write_text(json.dumps(metrics, indent=2) + "\n")
    (out / "report.md").write_text(report(metrics, failures))
    print(report(metrics, failures))
    sys.exit(1 if failures else 0)
