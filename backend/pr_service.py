"""
Requirement-to-PR orchestration helpers.
"""

from __future__ import annotations

import re
import uuid

from config import settings
from github_service import github_service
from models import RequirementPatchSet, RequirementPlan, RequirementResponse, RepoSnapshot


def _slugify(value: str) -> str:
    lowered = value.lower()
    cleaned = re.sub(r"[^a-z0-9]+", "-", lowered).strip("-")
    return cleaned[:40] or "update"


class PullRequestService:
    def create_requirement_pull_request(
        self,
        snapshot: RepoSnapshot,
        requirement: str,
        plan: RequirementPlan,
        patch_set: RequirementPatchSet,
    ) -> RequirementResponse:
        pr_url = None
        branch_name = None

        if patch_set.confidence >= settings.requirement_min_confidence:
            branch_name = f"bridgeai/{_slugify(requirement)}-{uuid.uuid4().hex[:6]}"
            pr_title = f"Aline AI Core: {requirement[:72]}"
            file_list = "\n".join(
                f"- `{file.path}`: {file.change_summary}" for file in patch_set.files
            )
            test_list = "\n".join(f"- {item}" for item in patch_set.test_plan) or "- No tests proposed"
            pr_body = (
                f"## Requirement\n\n{requirement}\n\n"
                f"## Summary\n\n{patch_set.summary}\n\n"
                f"## Planned files\n\n{file_list}\n\n"
                f"## Test plan\n\n{test_list}\n\n"
                f"## Confidence\n\n{patch_set.confidence:.2f}\n"
            )
            pr_url = github_service.create_pull_request(
                repo_url=snapshot.repo_url,
                files=patch_set.files,
                branch_name=branch_name,
                pr_title=pr_title,
                pr_body=pr_body,
                base_branch=snapshot.selected_branch or snapshot.default_branch,
            )

        return RequirementResponse(
            summary=patch_set.summary,
            files_to_change=[file.path for file in patch_set.files],
            test_plan=patch_set.test_plan or plan.test_plan,
            pr_url=pr_url,
            repo_sha=snapshot.repo_sha,
            confidence=patch_set.confidence,
            branch_name=branch_name,
        )


pr_service = PullRequestService()

