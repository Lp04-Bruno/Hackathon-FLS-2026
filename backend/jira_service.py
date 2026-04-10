"""
Jira issue creation via MCP Atlassian.
"""

from __future__ import annotations

import json
import os
import re
from contextlib import asynccontextmanager
from typing import Any, AsyncIterator

from config import settings
from models import JiraIssueCreateRequest, JiraIssueCreateResponse

try:
    from mcp.client.session import ClientSession
    from mcp.client.sse import sse_client
    from mcp.client.stdio import StdioServerParameters, stdio_client
    from mcp.client.streamable_http import streamablehttp_client

    MCP_AVAILABLE = True
except ImportError:  # pragma: no cover - runtime fallback
    ClientSession = Any
    StdioServerParameters = Any
    stdio_client = None
    sse_client = None
    streamablehttp_client = None
    MCP_AVAILABLE = False


class JiraService:
    tool_name = "jira_create_issue"

    @staticmethod
    def _sanitize_description(text: str) -> str:
        cleaned = (text or "").replace("\\r\\n", "\n").replace("\\n", "\n").replace("\r\n", "\n")
        cleaned = cleaned.replace("\t", "    ")
        cleaned = re.sub(r"[ \t]+\n", "\n", cleaned)
        cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
        cleaned = "\n".join(line.rstrip() for line in cleaned.splitlines())
        return cleaned.strip()

    @property
    def configured(self) -> bool:
        if not MCP_AVAILABLE or not settings.jira_auth_configured:
            return False

        transport = settings.jira_mcp_transport_resolved
        if transport == "stdio":
            return bool(settings.jira_mcp_command)
        if transport in {"sse", "streamable_http", "streamable-http"}:
            return bool(settings.jira_mcp_url)
        return False

    async def create_issue(
        self,
        request: JiraIssueCreateRequest,
    ) -> JiraIssueCreateResponse:
        if not MCP_AVAILABLE:
            raise RuntimeError(
                "The Python MCP client is not available in the active environment."
            )
        if not self.configured:
            raise ValueError(
                "Jira MCP is not configured. Set Jira credentials plus either "
                "`JIRA_MCP_COMMAND` for stdio or `JIRA_MCP_URL` for HTTP transport."
            )

        try:
            async with self._open_session() as session:
                await session.initialize()
                tools = await session.list_tools()
                available_tools = {tool.name for tool in tools.tools}
                if self.tool_name not in available_tools:
                    raise RuntimeError(
                        "The configured Jira MCP server does not expose `jira_create_issue`. "
                        "Check `READ_ONLY_MODE`, `TOOLSETS`, and your MCP server configuration."
                    )

                result = await session.call_tool(
                    self.tool_name,
                    self._build_tool_arguments(request),
                )
        except Exception as exc:
            raise RuntimeError(self._format_runtime_error(exc)) from exc

        message = self._extract_message(result)
        if result.isError:
            raise RuntimeError(message or "The Jira MCP server returned an error.")

        issue_key = self._extract_issue_key(result, message)
        issue_url = self._normalize_issue_url(
            self._extract_issue_url(result, message),
            issue_key,
        )
        return JiraIssueCreateResponse(
            status="ok",
            message=message or "Jira ticket created successfully.",
            issue_key=issue_key,
            issue_url=issue_url,
        )

    def _build_tool_arguments(
        self,
        request: JiraIssueCreateRequest,
    ) -> dict[str, Any]:
        arguments: dict[str, Any] = {
            "project_key": request.project_key,
            "summary": request.summary,
            "issue_type": request.issue_type,
        }
        if request.description:
            arguments["description"] = self._sanitize_description(request.description)
        if request.assignee:
            arguments["assignee"] = request.assignee
        if request.components:
            arguments["components"] = ",".join(request.components)

        additional_fields = dict(request.additional_fields)
        if request.labels:
            additional_fields["labels"] = request.labels
        if request.parent:
            additional_fields["parent"] = request.parent
        if request.epic_key:
            additional_fields["epicKey"] = request.epic_key
        if additional_fields:
            arguments["additional_fields"] = json.dumps(additional_fields)

        return arguments

    def _format_runtime_error(self, exc: Exception) -> str:
        message = self._flatten_exception_message(exc)
        transport = settings.jira_mcp_transport_resolved
        if transport in {"sse", "streamable_http", "streamable-http"}:
            default_message = (
                f"Could not connect to the Jira MCP server at `{settings.jira_mcp_url}`. "
                "Make sure the MCP server is running. "
                "If your backend runs locally, use `http://localhost:9000/mcp`. "
                "If your backend runs inside docker-compose, use `http://jira-mcp:9000/mcp`."
            )
            if self._looks_like_connection_error(message):
                return default_message
            return f"{default_message}\n\nDetails: {message}"
        return message

    @asynccontextmanager
    async def _open_session(self) -> AsyncIterator[ClientSession]:
        transport = settings.jira_mcp_transport_resolved
        timeout = settings.jira_mcp_timeout_seconds

        if transport == "stdio":
            env = os.environ.copy()
            if settings.jira_mcp_toolsets:
                env.setdefault("TOOLSETS", settings.jira_mcp_toolsets)
            server = StdioServerParameters(
                command=settings.jira_mcp_command,
                args=settings.jira_mcp_args,
                env=env,
            )
            assert stdio_client is not None
            async with stdio_client(server) as (read_stream, write_stream):
                async with ClientSession(read_stream, write_stream) as session:
                    yield session
            return

        if transport == "sse":
            assert sse_client is not None
            async with sse_client(
                settings.jira_mcp_url,
                timeout=timeout,
                sse_read_timeout=timeout * 6,
            ) as (read_stream, write_stream):
                async with ClientSession(read_stream, write_stream) as session:
                    yield session
            return

        if transport in {"streamable_http", "streamable-http"}:
            assert streamablehttp_client is not None
            async with streamablehttp_client(
                settings.jira_mcp_url,
                timeout=timeout,
                sse_read_timeout=timeout * 6,
            ) as (read_stream, write_stream, _):
                async with ClientSession(read_stream, write_stream) as session:
                    yield session
            return

        raise ValueError(
            "Unsupported Jira MCP transport. Use `stdio`, `sse`, or `streamable_http`."
        )

    @staticmethod
    def _extract_message(result: Any) -> str:
        text_parts: list[str] = []
        for item in getattr(result, "content", []) or []:
            item_type = getattr(item, "type", "")
            if item_type == "text" and getattr(item, "text", None):
                text_parts.append(str(item.text).strip())
                continue
            if item_type == "resource":
                resource = getattr(item, "resource", None)
                resource_text = getattr(resource, "text", None)
                if resource_text:
                    text_parts.append(str(resource_text).strip())

        if text_parts:
            return "\n".join(part for part in text_parts if part)

        structured = getattr(result, "structuredContent", None)
        if isinstance(structured, dict) and structured:
            return json.dumps(structured, ensure_ascii=True)
        return ""

    @staticmethod
    def _flatten_exception_message(exc: BaseException) -> str:
        if hasattr(exc, "exceptions"):
            parts = [
                JiraService._flatten_exception_message(inner)
                for inner in getattr(exc, "exceptions", [])
            ]
            parts = [part for part in parts if part]
            if parts:
                return " | ".join(parts)
        return str(exc).strip()

    @staticmethod
    def _looks_like_connection_error(message: str) -> bool:
        lowered = message.lower()
        markers = (
            "connect",
            "connection refused",
            "all connection attempts failed",
            "nodename nor servname",
            "name or service not known",
            "getaddrinfo",
            "failed to establish a new connection",
            "taskgroup",
        )
        return any(marker in lowered for marker in markers)

    @staticmethod
    def _extract_issue_key(result: Any, message: str) -> str | None:
        structured = getattr(result, "structuredContent", None)
        if isinstance(structured, dict):
            for key in ("issue_key", "issueKey", "key"):
                value = structured.get(key)
                if isinstance(value, str) and value.strip():
                    return value.strip()

        match = re.search(r"\b([A-Z][A-Z0-9]+-\d+)\b", message)
        return match.group(1) if match else None

    @staticmethod
    def _extract_issue_url(result: Any, message: str) -> str | None:
        structured = getattr(result, "structuredContent", None)
        if isinstance(structured, dict):
            for key in ("browse_url", "issue_url", "issueUrl", "url"):
                value = structured.get(key)
                if isinstance(value, str) and value.strip():
                    return value.strip()

        match = re.search(r"https?://[^\s)]+", message)
        return match.group(0) if match else None

    @staticmethod
    def _normalize_issue_url(issue_url: str | None, issue_key: str | None) -> str | None:
        cleaned = issue_url.strip().rstrip('\'",.;:') if issue_url else ""
        if cleaned:
            if "/browse/" in cleaned:
                return cleaned
            if "/rest/api/" in cleaned and issue_key:
                base = cleaned.split("/rest/api/", 1)[0].rstrip("/")
                if base:
                    return f"{base}/browse/{issue_key}"
            return cleaned

        if issue_key and settings.jira_url:
            return f"{settings.jira_url.rstrip('/')}/browse/{issue_key}"
        return None


jira_service = JiraService()
