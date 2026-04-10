"""
Application settings.
"""

from __future__ import annotations

import os
import shlex
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(dotenv_path=Path(__file__).resolve().with_name(".env"))


def _clean_env(name: str, default: str = "") -> str:
    value = (os.getenv(name, default) or "").strip()
    lowered = value.lower()
    placeholder_markers = (
        "your_",
        "_here",
        "changeme",
        "replace_me",
        "example",
    )
    if any(marker in lowered for marker in placeholder_markers):
        return ""
    return value


def _env_list(name: str, default: str = "") -> list[str]:
    raw_value = _clean_env(name, default)
    if not raw_value:
        return []
    return shlex.split(raw_value, posix=os.name != "nt")


@dataclass(frozen=True)
class Settings:
    gemini_api_key: str = _clean_env("GEMINI_API_KEY")
    gemini_fast_model: str = _clean_env(
        "GEMINI_FAST_MODEL", "gemini-3.1-flash-lite-preview"
    )
    gemini_reasoning_model: str = _clean_env(
        "GEMINI_REASONING_MODEL", "gemini-3.1-pro-preview"
    )
    gemini_audio_model: str = _clean_env(
        "GEMINI_AUDIO_MODEL", "gemini-3-flash-preview"
    )
    github_token: str = _clean_env("GITHUB_TOKEN")
    github_webhook_secret: str = _clean_env("GITHUB_WEBHOOK_SECRET")
    target_demo_repo: str = _clean_env(
        "TARGET_DEMO_REPO", "https://github.com/skleinke/ChefTreffHackFIChallenge_v2"
    )
    snapshot_max_files: int = int(os.getenv("SNAPSHOT_MAX_FILES", "120"))
    snapshot_max_file_chars: int = int(os.getenv("SNAPSHOT_MAX_FILE_CHARS", "60000"))
    snapshot_max_total_chars: int = int(
        os.getenv("SNAPSHOT_MAX_TOTAL_CHARS", "320000")
    )
    snapshot_cache_ttl_seconds: int = int(
        os.getenv("SNAPSHOT_CACHE_TTL_SECONDS", "45")
    )
    requirement_min_confidence: float = float(
        os.getenv("REQUIREMENT_MIN_CONFIDENCE", "0.55")
    )
    jira_url: str = _clean_env("JIRA_URL")
    jira_project_key: str = _clean_env("JIRA_PROJECT_KEY").upper()
    jira_username: str = _clean_env("JIRA_USERNAME")
    jira_api_token: str = _clean_env("JIRA_API_TOKEN")
    jira_personal_token: str = _clean_env("JIRA_PERSONAL_TOKEN")
    jira_mcp_transport: str = _clean_env("JIRA_MCP_TRANSPORT")
    jira_mcp_url: str = _clean_env("JIRA_MCP_URL")
    jira_mcp_command: str = _clean_env("JIRA_MCP_COMMAND")
    jira_mcp_args: list[str] = field(default_factory=lambda: _env_list("JIRA_MCP_ARGS"))
    jira_mcp_timeout_seconds: float = float(
        os.getenv("JIRA_MCP_TIMEOUT_SECONDS", "20")
    )
    jira_mcp_toolsets: str = _clean_env("JIRA_MCP_TOOLSETS", "jira_issues")

    @property
    def jira_mcp_transport_resolved(self) -> str:
        if self.jira_mcp_transport:
            return self.jira_mcp_transport.lower()
        if self.jira_mcp_url:
            return "streamable_http"
        return "stdio"

    @property
    def jira_auth_configured(self) -> bool:
        has_cloud_auth = bool(
            self.jira_url and self.jira_username and self.jira_api_token
        )
        has_pat_auth = bool(self.jira_url and self.jira_personal_token)
        return has_cloud_auth or has_pat_auth


settings = Settings()
