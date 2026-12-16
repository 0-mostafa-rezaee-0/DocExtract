<h1 align="center">Backend</h1>

# 1. Purpose

The FastAPI service that extracts fields from documents, validates them, and keeps the review records and audit trail.

# 2. Contents

| Path | What it is |
| --- | --- |
| `docextract/` | The extraction package (schema, extractors, validator, pipeline, API) |
| `tests/` | Unit, review-flow, API and evaluation-gate tests |
| `requirements.txt` | Runtime dependencies (pinned): FastAPI, Pydantic, httpx, Uvicorn, MCP SDK |
| `requirements-dev.txt` | Runtime plus pytest |
| `pytest.ini` | Test settings |
| `Dockerfile` | Container image for the API (build from the repository root) |

# 3. Usage

```bash
pip install -r requirements-dev.txt
pytest
uvicorn docextract.api:app --reload --port 8000
python -m docextract.mcp_server          # the pipeline as MCP tools, over stdio
```

Docker, from the repository root: `docker build -f backend/Dockerfile -t docextract . && docker run -p 8000:8000 docextract`.
