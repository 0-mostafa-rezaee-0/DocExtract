<h1 align="center">DocExtract</h1>

<p align="center">
  <b>Document-to-JSON extraction you can trust: every field carries its evidence, checks decide the confidence, and anything doubtful goes to a person before it is approved.</b><br>
  FastAPI · Next.js · MCP server · Pydantic schema · rule-based and LLM extractors (Ollama, any OpenAI-compatible API) · validation · human review with audit trail · evaluation gate in CI
</p>

<p align="center"><b>Live demo:</b> <a href="https://docextract-eosin.vercel.app">docextract-eosin.vercel.app</a></p>

<p align="center">
  <img alt="tests" src="https://img.shields.io/badge/tests-29%20passing-2E7D32">
  <img alt="silent errors" src="https://img.shields.io/badge/silent%20errors-0-2E7D32">
  <img alt="api key" src="https://img.shields.io/badge/API%20key-not%20needed-2E7D32">
  <img alt="license" src="https://img.shields.io/badge/license-MIT-blue">
</p>

<details>
<summary><b>Table of Contents</b></summary>

- [1. Why this project](#1-why-this-project)
- [2. What it does](#2-what-it-does)
- [3. Quick start](#3-quick-start)
- [4. Choosing an extractor](#4-choosing-an-extractor)
- [5. API](#5-api)
- [5.1. Use it from another agent (MCP)](#51-use-it-from-another-agent-mcp)
- [6. Evaluation](#6-evaluation)
- [7. Repository structure](#7-repository-structure)
- [8. Testing and CI](#8-testing-and-ci)
- [9. Roadmap](#9-roadmap)
- [10. License](#10-license)

</details>

# 1. Why this project

Pulling structured data out of documents is one of the most common real uses of LLMs, and one of the riskiest. A model can return a clean-looking JSON with a wrong dose or an invented value. In regulated work such as health or insurance, the question is not "how accurate is the model?" but **"which values can go through without a person, and which cannot?"**

DocExtract answers that with three rules:

- **Every value must quote its evidence** from the document. No evidence in the text means the value is treated as invented.
- **Checks decide confidence**, not the model: units, ranges, cross-field logic and the schema.
- **A person reviews whatever is doubtful**, and approval is blocked until they have. Every correction is kept with who made it and when.

The sample documents are six **fictional** drug labels (made-up products and companies, not medical advice).

# 2. What it does

1. **Extract** ten fields from a label: product, ingredient, strength, dosage form, route, manufacturer, indications, contraindications, maximum daily dose and storage temperature.
2. **Validate** every field and lower its confidence when a check fails, writing the reason.
3. **Route**: fields below the threshold, or with any issue, go to review; clean documents are approved automatically.
4. **Review** in the web page: confirm or correct each flagged field, then approve. You can also paste your own label text.
5. **Export** approved records only, as plain JSON.

See [docs/architecture.md](docs/architecture.md) for the flow and design decisions.

# 3. Quick start

```bash
# Backend
cd backend
pip install -r requirements-dev.txt
uvicorn docextract.api:app --reload --port 8000

# Frontend (new terminal)
cd frontend
npm install
NEXT_PUBLIC_API_URL=http://localhost:8000 npm run dev
```

Open http://localhost:3000, pick a label, and review it. No model or API key is needed: the default extractor runs offline.

# 4. Choosing an extractor

| `DOCEXTRACT_PROVIDER` | What it uses | Needs |
| --- | --- | --- |
| `rules` (default) | Regular expressions over the label's header and numbered sections | Nothing |
| `ollama` | A local model with JSON output, e.g. `llama3.1:8b` | Ollama running locally |
| `openai` | Any OpenAI-compatible endpoint with JSON mode | `DOCEXTRACT_BASE_URL`, and a key if the endpoint needs one |

All three go through the same validator, so an LLM's invented value is caught the same way. Settings are listed in [.env.example](.env.example).

# 5. API

| Method and path | What it does |
| --- | --- |
| `GET /health` | Status, number of documents, provider |
| `GET /documents` | Every document with its review status and open fields |
| `POST /documents` | Paste your own label text (`{name, text}`); kept in memory only, extracted at once |
| `GET /documents/{id}/text` | The source text |
| `POST /documents/{id}/extract` | Extract, validate and route; returns the record |
| `GET /documents/{id}/record` | The current record |
| `POST /documents/{id}/review` | `{reviewer, corrections, confirm, approve, note}`; 409 if approval is still blocked |
| `GET /export` | Approved records only |

## 5.1. Use it from another agent (MCP)

`python -m docextract.mcp_server` (from `backend/`) exposes the same pipeline as MCP tools over stdio: `list_documents`, `extract_document` (a sample or your own text) and `review_document`. The review rule still holds for agents: approval is refused while a flagged field is open, so the calling agent has to show those fields to its user first.

Example Claude Desktop entry:

```json
{
  "mcpServers": {
    "docextract": { "command": "python", "args": ["-m", "docextract.mcp_server"], "cwd": "/path/to/DocExtract/backend" }
  }
}
```

# 6. Evaluation

`python eval/run_eval.py` compares every field with hand-written gold answers, then plants 24 wrong values (invented evidence, unknown unit, impossible range, empty name) to check that validation catches them.

| Metric | Result | Gate |
| --- | --- | --- |
| Field accuracy | 100% (60 fields) | at least 95% |
| Silent errors (wrong and not sent to review) | 0 | 0 |
| Fields sent to review | 3.3% | - |
| Documents approved without review | 4 of 6 | - |
| Planted errors caught | 24 of 24 | 100% |

The two documents sent to review are the intended edge cases: a label with no maximum dose, and a label with two storage statements. CI runs this on every push and fails if a gate fails.

# 7. Repository structure

```text
DocExtract/
├── backend/            FastAPI service and the docextract package
│   ├── docextract/     schema, extractors, validator, pipeline, API
│   └── tests/
├── frontend/           Next.js review page
├── data/
│   ├── labels/         six fictional labels (.txt)
│   └── gold/           correct answers (.json)
├── eval/               evaluation script and results
├── api/                serverless entry point
├── docs/               architecture notes
└── .github/workflows/  CI
```

Every folder has its own README.

# 8. Testing and CI

`cd backend && pytest` runs 29 tests offline (LLM calls are mocked). GitHub Actions runs the backend tests and evaluation gate, posts the report to the job summary, and type-checks and builds the frontend.

# 9. Roadmap

- PDF input (text layer first, then scanned pages with OCR)
- Run the evaluation with an LLM extractor side by side with the rules
- Per-field thresholds learned from reviewer corrections
- Database storage for records and the audit trail

# 10. License

MIT. See [LICENSE](LICENSE).
