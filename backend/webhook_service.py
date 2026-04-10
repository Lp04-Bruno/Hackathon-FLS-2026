"""
Webhook-to-timeline event transformation.
"""

from __future__ import annotations

from gemini_service import gemini_service
from github_service import github_service, time_now
from models import TimelineEvent


class WebhookService:
    def build_event(self, event_name: str, payload: dict) -> TimelineEvent | None:
        repo = payload.get("repository") or {}
        repo_url = repo.get("html_url")
        repo_full_name = repo.get("full_name")
        if not repo_url or not repo_full_name:
            return None

        if event_name == "push":
            base = payload.get("before")
            head = payload.get("after")
            title = f"Push to {payload.get('ref', 'repository').split('/')[-1]}"
            sha_or_pr = head or ""
            event_type = "push"
        elif event_name == "pull_request":
            pull_request = payload.get("pull_request") or {}
            action = payload.get("action", "updated")
            merged = bool(pull_request.get("merged"))
            base = (pull_request.get("base") or {}).get("sha")
            head = (
                pull_request.get("merge_commit_sha")
                if merged
                else (pull_request.get("head") or {}).get("sha")
            )
            title = f"PR #{pull_request.get('number')}: {pull_request.get('title', 'update')}"
            sha_or_pr = pull_request.get("html_url") or head or ""
            event_type = "pr_merged" if merged else f"pull_request_{action}"
        else:
            return None

        if not base or not head:
            return None

        diff = github_service.get_diff_between(repo_url, base, head)
        explanation = gemini_service.explain_diff(
            repo_full_name=repo_full_name,
            diff=diff,
            event_type=event_type,
            title=title,
        )

        return TimelineEvent(
            repo_full_name=repo_full_name,
            event_type=event_type,
            title=explanation.title or title,
            business_summary=explanation.business_summary,
            sha_or_pr=sha_or_pr,
            created_at=time_now(),
        )


webhook_service = WebhookService()
