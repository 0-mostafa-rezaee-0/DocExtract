<h1 align="center">Architecture</h1>

# 1. Purpose

How DocExtract turns a document into JSON that a person can trust, and why each step exists.

# 2. Contents

## 2.1. Flow

```text
document (.txt)
   │
   ▼
extractor ──────────── rules (offline) | ollama | openai-compatible
   │  {field: value, confidence, evidence}
   ▼
validator ──────────── evidence in document? unit known? amount > 0?
   │                    min <= max? dose >= strength? schema valid?
   │  confidence lowered + issues added on every failed check
   ▼
router ─────────────── confidence < threshold or any issue → needs review
   │
   ├── nothing flagged → approved automatically
   └── flagged → person confirms or corrects each flagged field
                    │  every correction stored: field, old, new, who, when, note
                    ▼
                 approve (blocked while any flagged field is still open)
                    │
                    ▼
                 /export: approved records only
```

## 2.2. Design decisions

- **Evidence, not trust.** Every value must come with the text it was read from. If that text is not in the document, the value is treated as invented, whatever the model's confidence.
- **Confidence is earned.** The LLM's own confidence is ignored; checks decide it. This keeps the routing explainable.
- **Silent errors are the metric.** A wrong field that a person reviews is fine. A wrong field that is auto-approved is the failure that matters, so the evaluation gate requires zero.
- **Approval is a gate, not a button.** The API refuses approval while a flagged field is unhandled.
- **Audit trail.** Corrections keep the old value and the reviewer, so the record shows what the machine said and what a person changed.
- **Offline by default.** The rule extractor needs no model or key, so tests and CI are free and repeatable; the LLM extractors use the same validator.

# 3. Usage

Change the threshold with `DOCEXTRACT_REVIEW_THRESHOLD`, add checks in `backend/docextract/validator.py`, and add planted-error cases in `eval/run_eval.py`.
