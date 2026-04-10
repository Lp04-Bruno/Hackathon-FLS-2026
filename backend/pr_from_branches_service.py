"""
Create a pull request between existing branches with merge-conflict checks.
"""

from __future__ import annotations

import time

from github import Auth, Github, GithubException

from config import settings
from github_service import github_service


class MergeConflictError(RuntimeError):
    pass


class MergeabilityUnknownError(RuntimeError):
    pass


def _get_client() -> Github:
    if not settings.github_token:
        raise PermissionError(
            "GITHUB_TOKEN is required for creating pull requests via the API."
        )
    return Github(auth=Auth.Token(settings.github_token))


def _resolve_repo(client: Github, repo_url: str):
    repo_name = github_service.parse_repo_url(repo_url)
    return client.get_repo(repo_name)


def _ensure_branch_exists(repo, branch: str, label: str) -> None:
    try:
        repo.get_branch(branch)
    except GithubException as exc:
        if exc.status == 404:
            repo_name = getattr(repo, "full_name", "unknown repo")
            raise ValueError(
                f"{label} not found in {repo_name}: {branch}"
            ) from exc
        raise


def _wait_for_mergeable(
    repo,
    pr_number: int,
    timeout_seconds: int,
    poll_interval_seconds: float,
):
    deadline = time.time() + timeout_seconds
    while time.time() < deadline:
        pr = repo.get_pull(pr_number)
        # GitHub may return mergeable=None while computing mergeability.
        if pr.mergeable is not None and pr.mergeable_state != "unknown":
            return pr
        time.sleep(poll_interval_seconds)
    raise MergeabilityUnknownError(
        "GitHub did not finish mergeability checks in time."
    )


def create_pr_from_branches(
    *,
    repo_url: str,
    base_branch: str,
    head_branch: str,
    title: str,
    body: str | None = None,
    draft: bool = True,
    head_repo_url: str | None = None,
    allow_conflicts: bool = False,
    mergeable_timeout_seconds: int = 12,
    mergeable_poll_interval_seconds: float = 0.5,
) -> str:
    """
    Create a pull request from head_branch into base_branch.

    Parameters:
    - repo_url: Target repo URL (upstream).
    - base_branch: Base branch in the target repo.
    - head_branch: Branch name in either the target repo or head_repo_url.
    - title/body/draft: PR metadata.
    - head_repo_url: Optional repo URL that owns head_branch (fork).
    - allow_conflicts: If False, raise on merge conflicts; the PR remains open.
    """
    client = _get_client()
    upstream_repo = _resolve_repo(client, repo_url)

    _ensure_branch_exists(upstream_repo, base_branch, "Base branch")

    if head_repo_url:
        head_repo = _resolve_repo(client, head_repo_url)
        _ensure_branch_exists(head_repo, head_branch, "Head branch")
        head_ref = f"{head_repo.owner.login}:{head_branch}"
    else:
        _ensure_branch_exists(upstream_repo, head_branch, "Head branch")
        head_ref = head_branch

    pr = upstream_repo.create_pull(
        title=title,
        body=body or "",
        head=head_ref,
        base=base_branch,
        draft=draft,
    )

    if allow_conflicts:
        return pr.html_url

    try:
        pr = _wait_for_mergeable(
            upstream_repo,
            pr.number,
            timeout_seconds=mergeable_timeout_seconds,
            poll_interval_seconds=mergeable_poll_interval_seconds,
        )
    except MergeabilityUnknownError:
        # Leave PR open, but report clearly that mergeability was not ready.
        raise

    if pr.mergeable is False or pr.mergeable_state == "dirty":
        raise MergeConflictError(
            "Merge conflicts detected. The PR was created but not merged."
        )

    return pr.html_url
