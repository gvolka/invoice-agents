"""Settings, read from .env."""

import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

PLACEHOLDER = "your-key-here"
READER_MODEL = os.environ.get("READER_MODEL", "claude-opus-5-6")
INVESTIGATOR_MODEL = os.environ.get("INVESTIGATOR_MODEL", "claude-opus-5-6")


def api_key():
    """Return the key, or None if it is missing or still the placeholder."""
    value = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    return None if value in ("", PLACEHOLDER) else value
