"""Runtime settings, read from environment variables (see .env.example)."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Settings:
    docs_dir: Path = field(default_factory=lambda: Path(os.getenv("DOCEXTRACT_DOCS_DIR", REPO_ROOT / "data" / "labels")))
    review_threshold: float = field(default_factory=lambda: float(os.getenv("DOCEXTRACT_REVIEW_THRESHOLD", 0.8)))
    provider: str = field(default_factory=lambda: os.getenv("DOCEXTRACT_PROVIDER", "rules"))
    model: str = field(default_factory=lambda: os.getenv("DOCEXTRACT_MODEL", "llama3.1:8b"))
    base_url: str = field(default_factory=lambda: os.getenv("DOCEXTRACT_BASE_URL", ""))
    api_key: str = field(default_factory=lambda: os.getenv("DOCEXTRACT_API_KEY", ""))
    timeout_s: float = field(default_factory=lambda: float(os.getenv("DOCEXTRACT_TIMEOUT_S", 60)))


def get_settings() -> Settings:
    return Settings()
