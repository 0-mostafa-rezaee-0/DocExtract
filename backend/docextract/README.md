<h1 align="center">docextract package</h1>

# 1. Purpose

The core logic: turn a document into typed JSON, check every field, and decide what a person must review.

# 2. Contents

| Path | What it is |
| --- | --- |
| `schemas.py` | The target fields and the typed `DrugLabel` model; every field carries value, confidence, evidence and issues |
| `extractors.py` | `rules` (offline regular expressions), `ollama` and `openai` (LLM with JSON output and evidence quotes) |
| `validator.py` | Checks that lower confidence: evidence must exist in the document, known units, positive amounts, valid ranges, dose vs strength, schema |
| `pipeline.py` | Runs extract + validate, flags fields for review, and stores records with an audit trail of corrections |
| `scoring.py` | Field-level comparison with gold answers |
| `api.py` | HTTP endpoints |
| `mcp_server.py` | The same pipeline as MCP tools for other agents: `list_documents`, `extract_document`, `review_document` |
| `config.py` | Settings from environment variables |

# 3. Usage

```python
from docextract.extractors import RuleExtractor
from docextract.pipeline import run
record = run("aurelix", open("../data/labels/aurelix.txt").read(), RuleExtractor(), 0.8)
print(record.status, record.needs_review)
```
