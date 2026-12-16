<h1 align="center">Serverless entry</h1>

# 1. Purpose

A one-file entry point that exposes the same FastAPI app to a serverless Python runtime such as Vercel's.

# 2. Contents

| Path | What it is |
| --- | --- |
| `index.py` | Adds `backend/` to the import path and imports `app` |

# 3. Usage

The root `requirements.txt` lists the packages the serverless runtime installs.
