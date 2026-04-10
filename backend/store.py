"""
In-memory MVP store for connected repos and timeline events.
"""

from __future__ import annotations

from collections import defaultdict

from models import RepoWorkspace, TimelineEvent

WORKSPACES: dict[str, RepoWorkspace] = {}
EVENTS_BY_REPO: dict[str, list[TimelineEvent]] = defaultdict(list)
SEEN_DELIVERY_IDS: set[str] = set()


def upsert_workspace(workspace: RepoWorkspace) -> RepoWorkspace:
    WORKSPACES[workspace.repo_full_name] = workspace
    return workspace


def get_workspace(repo_full_name: str) -> RepoWorkspace | None:
    return WORKSPACES.get(repo_full_name)


def add_event(event: TimelineEvent) -> TimelineEvent:
    EVENTS_BY_REPO[event.repo_full_name].insert(0, event)
    workspace = WORKSPACES.get(event.repo_full_name)
    if workspace:
        WORKSPACES[event.repo_full_name] = workspace.model_copy(
            update={
                "latest_event_at": event.created_at,
                "latest_event_title": event.title,
            }
        )
    return event


def list_events(repo_full_name: str) -> list[TimelineEvent]:
    return EVENTS_BY_REPO.get(repo_full_name, [])


def mark_delivery_seen(delivery_id: str) -> bool:
    if delivery_id in SEEN_DELIVERY_IDS:
        return False
    SEEN_DELIVERY_IDS.add(delivery_id)
    return True
