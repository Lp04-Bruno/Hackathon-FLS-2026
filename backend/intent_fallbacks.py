from __future__ import annotations

from models import IntentClassification
from request_parsing import extract_project_key, extract_repo_url


def is_reset_command(message: str) -> bool:
    return message.lower().strip() in {"reset", "stop", "exit", "cancel", "clear"}


def fallback_intent(message: str, active_flow: str | None) -> IntentClassification:
    lowered = message.lower()
    extracted_repo = extract_repo_url(message)
    if is_reset_command(message):
        return IntentClassification(intent="session_reset", confidence=1.0, repo_url=extracted_repo)
    if extracted_repo:
        return IntentClassification(intent="repo_connect", confidence=0.98, repo_url=extracted_repo)
    if active_flow == "task_creator":
        return IntentClassification(intent="task_creator", confidence=0.75, task_summary=message)
    if "jira" in lowered and any(term in lowered for term in ("ticket", "issue", "task", "erstelle", "create")):
        return IntentClassification(
            intent="jira_ticket",
            confidence=0.8,
            task_summary=message,
            jira_project_key=extract_project_key(message),
        )
    if any(term in lowered for term in ("docs", "documentation", "onboarding", "architecture")):
        return IntentClassification(intent="documentation", confidence=0.74, scope="full", task_summary=message)
    if any(term in lowered for term in ("what changed", "recent changes", "timeline", "history", "changelog")):
        return IntentClassification(intent="recent_changes", confidence=0.72, task_summary=message)
    if any(term in lowered for term in ("explain", "how does", "what does", "walk me through", "erkl", "code")):
        return IntentClassification(intent="code_explanation", confidence=0.7, task_summary=message)
    if any(term in lowered for term in ("feature", "implement", "build", "create", "add", "fix")):
        return IntentClassification(intent="task_creator", confidence=0.7, task_summary=message)
    return IntentClassification(intent="repo_question", confidence=0.55, task_summary=message)
