from __future__ import annotations

import re


def extract_repo_url(message: str) -> str | None:
    match = re.search(r"(https?://github\.com/[\w\-\.]+/[\w\-\.]+)", message)
    return match.group(1) if match else None


def extract_project_key(message: str) -> str | None:
    match = re.search(r"\b([A-Z][A-Z0-9]{1,9})-\d+\b", message)
    if match:
        return match.group(1)
    inline = re.search(r"\b(?:in|im|projekt|project)\s+([A-Z][A-Z0-9]{1,9})\b", message)
    return inline.group(1) if inline else None
