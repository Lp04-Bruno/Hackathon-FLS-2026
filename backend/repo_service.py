"""
Workspace helpers for connected repositories.
"""

from __future__ import annotations

from github_service import time_now
from models import RepoSnapshot, RepoWorkspace
from store import get_workspace, upsert_workspace


class RepoService:
    def sync_workspace(self, snapshot: RepoSnapshot) -> RepoWorkspace:
        existing = get_workspace(snapshot.repo_full_name)
        if existing:
            workspace = existing.model_copy(
                update={
                    "repo_url": snapshot.repo_url,
                    "default_branch": snapshot.default_branch,
                    "selected_branch": snapshot.selected_branch,
                    "last_seen_sha": snapshot.repo_sha,
                }
            )
        else:
            workspace = RepoWorkspace(
                repo_url=snapshot.repo_url,
                repo_full_name=snapshot.repo_full_name,
                default_branch=snapshot.default_branch,
                selected_branch=snapshot.selected_branch,
                last_seen_sha=snapshot.repo_sha,
                connected_at=time_now(),
            )
        return upsert_workspace(workspace)


repo_service = RepoService()

