"""
GitHub read/write helpers for the Aline AI Core MVP.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import re
import time

from github import Auth, Github, GithubException, UnknownObjectException

from config import settings
from models import FilePatch, RepoFile, RepoFilePreview, RepoMap, RepoSnapshot, RepoWorkspace

SKIP_DIRS = {
    ".git",
    ".next",
    "__pycache__",
    "build",
    "dist",
    "node_modules",
    "venv",
    ".venv",
}

BINARY_EXTENSIONS = {
    ".avi",
    ".dll",
    ".dylib",
    ".eot",
    ".exe",
    ".gif",
    ".gz",
    ".ico",
    ".jpeg",
    ".jpg",
    ".mp3",
    ".mp4",
    ".pdf",
    ".png",
    ".so",
    ".svg",
    ".tar",
    ".ttf",
    ".woff",
    ".woff2",
    ".zip",
}

# SHA-based caches — keyed by repo:sha, never expire for the same commit
_SNAPSHOT_CACHE: dict[str, RepoSnapshot] = {}
_MAP_CACHE: dict[str, RepoMap] = {}
_FILE_CACHE: dict[str, RepoFile] = {}  # keyed by "repo:sha:path"

# Track last known SHA per repo for fast "did it change?" checks
_HEAD_SHA_CACHE: dict[str, tuple[float, str]] = {}  # repo:branch -> (timestamp, sha)
HEAD_SHA_TTL = 30  # seconds before re-checking the SHA


def time_now():
    from datetime import datetime, timezone

    return datetime.now(timezone.utc)


class GitHubService:
    def __init__(self) -> None:
        self._read_client: Github | None = None
        self._write_client: Github | None = None

    @property
    def write_enabled(self) -> bool:
        return bool(settings.github_token)

    def can_write_repo(self, repo_url: str) -> bool:
        if not settings.github_token:
            return False
        repo = self._get_repo(repo_url, require_write=False)
        permissions = getattr(repo, "permissions", None)
        return bool(permissions and getattr(permissions, "push", False))

    def get_authenticated_login(self) -> str:
        if not settings.github_token:
            raise PermissionError("GITHUB_TOKEN is required for authenticated GitHub actions.")
        return self._get_client(require_write=False).get_user().login

    def can_submit_changes(self, repo_url: str) -> bool:
        if not settings.github_token:
            return False
        repo = self._get_repo(repo_url, require_write=False)
        if self.can_write_repo(repo_url):
            return True
        if getattr(repo, "parent", None) is not None:
            return True
        return not repo.private

    def parse_repo_url(self, repo_url: str) -> str:
        if re.match(r"^[\w.-]+/[\w.-]+$", repo_url):
            return repo_url

        match = re.search(r"github\.com[/:](.+?/.+?)(?:\.git)?/?$", repo_url)
        if match:
            return match.group(1)

        raise ValueError(
            f"Cannot parse GitHub repo URL: {repo_url}. Expected format owner/repo."
        )

    def _get_client(self, require_write: bool = False) -> Github:
        if require_write:
            if not settings.github_token:
                raise PermissionError(
                    "GITHUB_TOKEN is required for branch, commit, and PR creation."
                )
            if self._write_client is None:
                self._write_client = Github(auth=Auth.Token(settings.github_token))
            return self._write_client

        if self._read_client is None:
            self._read_client = (
                Github(auth=Auth.Token(settings.github_token))
                if settings.github_token
                else Github()
            )
        return self._read_client

    def _get_repo(self, repo_url: str, require_write: bool = False):
        repo_name = self.parse_repo_url(repo_url)
        return self._get_client(require_write=require_write).get_repo(repo_name)

    def _find_existing_fork(self, upstream_repo):
        owner_login = self.get_authenticated_login()
        try:
            candidate = self._get_client(require_write=True).get_repo(
                f"{owner_login}/{upstream_repo.name}"
            )
        except UnknownObjectException:
            return None
        if getattr(candidate, "fork", False):
            parent = getattr(candidate, "parent", None)
        if parent and parent.full_name == upstream_repo.full_name:
            return candidate
        return None

    def prepare_repo_for_changes(self, repo_url: str) -> None:
        if not settings.github_token:
            raise PermissionError(
                "GITHUB_TOKEN is required for branch, commit, and PR creation."
            )
        repo = self._get_repo(repo_url, require_write=False)
        if self.can_write_repo(repo_url):
            return
        if getattr(repo, "parent", None) is not None:
            return
        if repo.private:
            raise PermissionError(
                "This private repository is not writable with the configured token."
            )
        self._ensure_fork(repo)

    def _ensure_fork(self, upstream_repo):
        existing = self._find_existing_fork(upstream_repo)
        if existing is not None:
            return existing

        user = self._get_client(require_write=True).get_user()
        try:
            user.create_fork(upstream_repo)
        except GithubException as exc:
            if exc.status == 403:
                raise PermissionError(
                    "This GitHub token cannot create forks via API. "
                    "Create the fork manually in GitHub and connect your fork URL, "
                    "or use a classic PAT / GitHub App with fork support."
                ) from exc
            raise

        for _ in range(30):
            time.sleep(2)
            refreshed = self._find_existing_fork(upstream_repo)
            if refreshed is not None:
                return refreshed

        raise RuntimeError(
            "Fork creation was started but the fork did not become available in time."
        )

    @staticmethod
    def _resolve_branch_name(repo, branch: str | None = None) -> str:
        candidate = (branch or repo.default_branch or "").strip()
        if not candidate:
            raise ValueError("No branch name is available for this repository.")
        try:
            repo.get_branch(candidate)
        except UnknownObjectException as exc:
            raise ValueError(f"Branch not found: {candidate}") from exc
        except GithubException as exc:
            if exc.status == 404:
                raise ValueError(f"Branch not found: {candidate}") from exc
            raise
        return candidate

    def _should_skip(self, path: str) -> bool:
        parts = path.split("/")
        if any(part in SKIP_DIRS for part in parts):
            return True
        _, ext = os.path.splitext(path)
        return ext.lower() in BINARY_EXTENSIONS

    def list_branches(self, repo_url: str) -> list[str]:
        repo = self._get_repo(repo_url)
        branches = [branch.name for branch in repo.get_branches()]
        return sorted(branches, key=str.lower)

    def get_head_sha(self, repo_url: str, branch: str | None = None) -> tuple[str, str, str]:
        """Fast SHA check — returns (full_name, branch, sha). Cached for HEAD_SHA_TTL seconds."""
        repo_name = self.parse_repo_url(repo_url)
        repo = self._get_repo(repo_url)
        resolved_branch = self._resolve_branch_name(repo, branch)
        cache_key = f"{repo_name}:{resolved_branch}"
        cached = _HEAD_SHA_CACHE.get(cache_key)
        if cached and (time.time() - cached[0]) < HEAD_SHA_TTL:
            return repo.full_name, resolved_branch, cached[1]
        sha = repo.get_branch(resolved_branch).commit.sha
        _HEAD_SHA_CACHE[cache_key] = (time.time(), sha)
        return repo.full_name, resolved_branch, sha

    def get_repo_workspace(self, repo_url: str, branch: str | None = None) -> RepoWorkspace:
        repo = self._get_repo(repo_url)
        resolved_branch = self._resolve_branch_name(repo, branch)
        head_sha = repo.get_branch(resolved_branch).commit.sha
        return RepoWorkspace(
            repo_url=repo.html_url,
            repo_full_name=repo.full_name,
            default_branch=repo.default_branch,
            selected_branch=resolved_branch,
            last_seen_sha=head_sha,
            connected_at=time_now(),
        )

    def get_repo_map(self, repo_url: str, branch: str | None = None) -> RepoMap:
        """Lightweight pass: single Git Tree API call returns all paths + sizes.
        SHA-based cache — same commit = instant cache hit."""
        full_name, resolved_branch, head_sha = self.get_head_sha(repo_url, branch=branch)
        cache_key = f"{full_name}:{head_sha}"
        cached = _MAP_CACHE.get(cache_key)
        if cached:
            return cached

        repo = self._get_repo(repo_url)
        tree = repo.get_git_tree(head_sha, recursive=True)
        previews: list[RepoFilePreview] = []
        truncated = tree.raw_data.get("truncated", False)

        for entry in tree.tree:
            if entry.type != "blob":
                continue
            if self._should_skip(entry.path):
                continue
            previews.append(RepoFilePreview(
                path=entry.path,
                size=entry.size or 0,
            ))

        repo_map = RepoMap(
            repo_url=repo.html_url,
            repo_full_name=full_name,
            default_branch=repo.default_branch,
            selected_branch=resolved_branch,
            repo_sha=head_sha,
            files=sorted(previews, key=lambda f: f.path),
            total_files=len(previews),
            truncated=truncated,
        )
        _MAP_CACHE[cache_key] = repo_map
        return repo_map

    def get_repo_snapshot(self, repo_url: str, branch: str | None = None) -> RepoSnapshot:
        repo = self._get_repo(repo_url)
        resolved_branch = self._resolve_branch_name(repo, branch)
        head_sha = repo.get_branch(resolved_branch).commit.sha
        cache_key = f"{repo.full_name}:{head_sha}"
        cached = _SNAPSHOT_CACHE.get(cache_key)

        if cached and (time.time() - cached[0]) < settings.snapshot_cache_ttl_seconds:
            return cached[1]

        files: list[RepoFile] = []
        contents = repo.get_contents("", ref=head_sha)
        total_chars = 0
        truncated = False

        while contents:
            item = contents.pop(0)
            if item.type == "dir":
                if item.name not in SKIP_DIRS:
                    contents.extend(repo.get_contents(item.path, ref=head_sha))
                continue

            if self._should_skip(item.path):
                continue
            if item.size and item.size > settings.snapshot_max_file_chars:
                truncated = True
                continue
            try:
                decoded = item.decoded_content.decode("utf-8", errors="replace")
            except (GithubException, UnicodeDecodeError):
                truncated = True
                continue

            if not decoded.strip():
                continue

            clipped = decoded[: settings.snapshot_max_file_chars]
            total_chars += len(clipped)
            files.append(RepoFile(path=item.path, content=clipped))

            if len(files) >= settings.snapshot_max_files:
                truncated = True
                break
            if total_chars >= settings.snapshot_max_total_chars:
                truncated = True
                break

        snapshot = RepoSnapshot(
            repo_url=repo.html_url,
            repo_full_name=repo.full_name,
            default_branch=repo.default_branch,
            selected_branch=resolved_branch,
            repo_sha=head_sha,
            files=sorted(files, key=lambda file: file.path),
            truncated=truncated,
        )
        _SNAPSHOT_CACHE[cache_key] = (time.time(), snapshot)
        return snapshot

    def get_repo_tree(self, repo_url: str) -> list[str]:
        return [file.path for file in self.get_repo_snapshot(repo_url).files]

    def get_file_contents(self, repo_url: str, paths: list[str], ref: str | None = None) -> list[RepoFile]:
        """Fetch file contents with per-file SHA-based cache.
        Files already fetched for the same commit are served from cache instantly."""
        repo_name = self.parse_repo_url(repo_url)
        repo = self._get_repo(repo_url)
        resolved_ref = ref or repo.default_branch

        files: list[RepoFile] = []
        paths_to_fetch: list[str] = []

        # Check cache first
        for path in paths:
            cache_key = f"{repo_name}:{resolved_ref}:{path}"
            cached = _FILE_CACHE.get(cache_key)
            if cached:
                files.append(cached)
            else:
                paths_to_fetch.append(path)

        # Fetch only missing files
        for path in paths_to_fetch:
            try:
                content = repo.get_contents(path, ref=resolved_ref)
            except UnknownObjectException:
                continue
            if isinstance(content, list):
                continue
            decoded = content.decoded_content.decode("utf-8", errors="replace")
            file = RepoFile(
                path=path,
                content=decoded[: settings.snapshot_max_file_chars],
            )
            cache_key = f"{repo_name}:{resolved_ref}:{path}"
            _FILE_CACHE[cache_key] = file
            files.append(file)

        return files

    def get_diff_between(self, repo_url: str, base: str, head: str) -> str:
        repo = self._get_repo(repo_url)
        comparison = repo.compare(base, head)
        diff_parts: list[str] = []
        for file in comparison.files:
            diff_parts.append(f"--- a/{file.filename}\n+++ b/{file.filename}")
            if file.patch:
                diff_parts.append(file.patch)
        diff = "\n".join(diff_parts) or "No differences found."
        return diff[:120000]

    def create_pull_request(
        self,
        repo_url: str,
        files: list[FilePatch],
        branch_name: str,
        pr_title: str,
        pr_body: str,
        base_branch: str | None = None,
    ) -> str:
        if not settings.github_token:
            raise PermissionError(
                "GITHUB_TOKEN is required for branch, commit, and PR creation."
            )

        connected_repo = self._get_repo(repo_url, require_write=False)
        parent_repo = getattr(connected_repo, "parent", None)
        upstream_repo = parent_repo if parent_repo is not None else connected_repo
        write_directly = self.can_write_repo(repo_url)
        if write_directly or parent_repo is not None:
            working_repo = self._get_repo(repo_url, require_write=True)
        else:
            working_repo = self._ensure_fork(upstream_repo)
        resolved_base_branch = self._resolve_branch_name(upstream_repo, base_branch)
        base_ref = upstream_repo.get_git_ref(f"heads/{resolved_base_branch}")
        working_repo.create_git_ref(
            ref=f"refs/heads/{branch_name}", sha=base_ref.object.sha
        )

        for file in files:
            try:
                existing = working_repo.get_contents(file.path, ref=branch_name)
                working_repo.update_file(
                    path=file.path,
                    message=f"feat: {pr_title}",
                    content=file.content,
                    sha=existing.sha,
                    branch=branch_name,
                )
            except UnknownObjectException:
                working_repo.create_file(
                    path=file.path,
                    message=f"feat: {pr_title}",
                    content=file.content,
                    branch=branch_name,
                )

        head_ref = (
            branch_name
            if write_directly and parent_repo is None
            else f"{self.get_authenticated_login()}:{branch_name}"
        )

        pr = upstream_repo.create_pull(
            title=pr_title,
            body=pr_body,
            head=head_ref,
            base=resolved_base_branch,
            draft=True,
        )
        return pr.html_url

    def create_issue(
        self,
        repo_url: str,
        title: str,
        body: str,
        labels: list[str] | None = None,
    ) -> dict:
        """Create a GitHub Issue on the repo and return its URL + number."""
        repo = self._get_repo(repo_url, require_write=False)
        issue = repo.create_issue(
            title=title,
            body=body,
            labels=labels or [],
        )
        return {
            "issue_number": issue.number,
            "issue_url": issue.html_url,
            "title": issue.title,
        }

    def verify_webhook_signature(self, body: bytes, signature: str | None) -> bool:
        if not settings.github_webhook_secret:
            return True
        if not signature:
            return False
        expected = "sha256=" + hmac.new(
            settings.github_webhook_secret.encode("utf-8"),
            body,
            hashlib.sha256,
        ).hexdigest()
        return hmac.compare_digest(signature, expected)


github_service = GitHubService()
