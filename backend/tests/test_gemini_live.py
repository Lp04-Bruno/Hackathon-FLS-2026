"""
Live Gemini API tests — verify that the API key works and models respond.
Run:  python -m pytest tests/test_gemini_live.py -v -s
"""

import os
import sys

try:
    import pytest
except ModuleNotFoundError:  # pragma: no cover - optional local dependency
    pytest = None

# allow imports from backend/
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from dotenv import load_dotenv
from pathlib import Path

load_dotenv(dotenv_path=Path(__file__).resolve().parent.parent / ".env")

from google import genai
from google.genai import types

API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
FAST_MODEL = os.getenv("GEMINI_FAST_MODEL", "gemini-3.1-flash-preview")
REASONING_MODEL = os.getenv("GEMINI_REASONING_MODEL", "gemini-3.1-pro-preview")


if pytest is not None:
    @pytest.fixture(scope="module")
    def client():
        if not API_KEY:
            pytest.skip("GEMINI_API_KEY not set")
        return genai.Client(api_key=API_KEY)
else:
    client = None


# ── 1. Basic connectivity: simple prompt ────────────────────────────
def test_simple_prompt(client):
    """Send a trivial prompt and check we get a non-empty reply."""
    response = client.models.generate_content(
        model=FAST_MODEL,
        contents="Reply with exactly: hello world",
    )
    text = (getattr(response, "text", None) or "").strip()
    print(f"\n[simple_prompt] response: {text!r}")
    assert len(text) > 0, "Gemini returned an empty response"


# ── 2. Flash model with thinking ────────────────────────────────────
def test_flash_with_thinking(client):
    """Verify flash model works with thinkingConfig."""
    response = client.models.generate_content(
        model=FAST_MODEL,
        contents="What is 2 + 2? Reply with just the number.",
        config=types.GenerateContentConfig(
            temperature=1.0,
            thinkingConfig=types.ThinkingConfig(thinkingLevel="low"),
        ),
    )
    text = (getattr(response, "text", None) or "").strip()
    print(f"\n[flash_thinking] response: {text!r}")
    assert "4" in text


# ── 3. Pro / reasoning model ────────────────────────────────────────
def test_reasoning_model(client):
    """Verify the reasoning model also responds."""
    response = client.models.generate_content(
        model=REASONING_MODEL,
        contents="Name one programming language. Reply with just the name.",
        config=types.GenerateContentConfig(
            temperature=1.0,
            thinkingConfig=types.ThinkingConfig(thinkingLevel="low"),
        ),
    )
    text = (getattr(response, "text", None) or "").strip()
    print(f"\n[reasoning_model] response: {text!r}")
    assert len(text) > 0


# ── 4. Structured JSON output ───────────────────────────────────────
def test_structured_json_output(client):
    """Verify JSON-mode structured output works (used by our service)."""
    from pydantic import BaseModel

    class SimpleAnswer(BaseModel):
        answer: str
        confidence: float

    response = client.models.generate_content(
        model=FAST_MODEL,
        contents="What is the capital of Germany? Be confident.",
        config=types.GenerateContentConfig(
            temperature=1.0,
            responseMimeType="application/json",
            responseJsonSchema=SimpleAnswer.model_json_schema(),
            thinkingConfig=types.ThinkingConfig(thinkingLevel="low"),
        ),
    )
    raw = (getattr(response, "text", None) or "").strip()
    print(f"\n[structured_json] raw: {raw!r}")
    parsed = SimpleAnswer.model_validate_json(raw)
    assert "berlin" in parsed.answer.lower()
    assert 0 < parsed.confidence <= 1.0


# ── 5. List available models (sanity check) ─────────────────────────
def test_list_models(client):
    """Verify we can list models — confirms API key has proper access."""
    models = list(client.models.list())
    names = [m.name for m in models]
    print(f"\n[list_models] found {len(names)} models")
    assert len(names) > 0, "No models returned"
