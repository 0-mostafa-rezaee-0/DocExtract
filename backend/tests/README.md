<h1 align="center">Tests</h1>

# 1. Purpose

Tests for every part of the pipeline. They run offline: LLM calls are replaced with a mock HTTP transport.

# 2. Contents

| Path | What it is |
| --- | --- |
| `test_extractors.py` | Rule extraction, LLM JSON parsing, Ollama and OpenAI-compatible request shapes |
| `test_validator.py` | Each validation check, including invented evidence |
| `test_review.py` | Auto-approval, blocked approval, audited corrections, restart from disk |
| `test_api.py` | Extract, review and export over HTTP, and error codes |
| `test_mcp_server.py` | MCP tools listed, extract/review round trip, call through the protocol layer |
| `test_eval_gate.py` | The evaluation gates must pass |
| `conftest.py` | Import paths |

# 3. Usage

```bash
cd backend && pytest
```
