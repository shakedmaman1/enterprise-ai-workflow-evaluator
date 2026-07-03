"""Application configuration loaded from environment variables."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")

DEFAULT_OPENAI_MODEL = "gpt-4o-mini"
DEFAULT_DATABASE_PATH = "outputs/workflow_evaluator.db"
PLACEHOLDER_API_KEY = "your_openai_api_key_here"


def _parse_bool(value: str | None, default: bool) -> bool:
    """Parse common truthy/falsey environment string values."""
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def get_mock_mode() -> bool:
    """Return whether the application should use mock LLM mode."""
    return _parse_bool(os.getenv("MOCK_MODE"), default=True)


def get_openai_api_key() -> str | None:
    """Return the OpenAI API key when configured, otherwise None."""
    key = os.getenv("OPENAI_API_KEY")
    if not key:
        return None
    cleaned = key.strip()
    if not cleaned or cleaned == PLACEHOLDER_API_KEY:
        return None
    return cleaned


def get_openai_model() -> str:
    """Return the OpenAI model name used for real LLM calls."""
    return os.getenv("OPENAI_MODEL", DEFAULT_OPENAI_MODEL).strip()


def get_database_path() -> str:
    """Return the SQLite database path for workflow logging."""
    return os.getenv("DATABASE_PATH", DEFAULT_DATABASE_PATH).strip()
