"""
Prompt loading and rendering helpers.
"""

from __future__ import annotations

import os
import re
from functools import lru_cache
from pathlib import Path

from models import RepoFile, RepoFilePreview, RepoMap, RepoSnapshot, RequirementPlan, TaskCreatorState

PROMPTS_DIR = Path(
    os.getenv(
        "PROMPTS_DIR",
        str(Path(__file__).resolve().parent.parent / "prompts"),
    )
).resolve()


def format_repo_context(files: list[RepoFile]) -> str:
    parts: list[str] = []
    for file in files:
        parts.append(f"=== FILE: {file.path} ===")
        parts.append(file.content)
        parts.append("=== END FILE ===")
    return "\n\n".join(parts)


def format_repo_map(previews: list[RepoFilePreview]) -> str:
    parts: list[str] = []
    for f in previews:
        parts.append(f"  {f.path}  ({f.size} bytes)")
    return "\n".join(parts)


def load_prompt_markdown(relative_path: str) -> str:
    prompt_path = PROMPTS_DIR / relative_path
    if not prompt_path.is_file():
        raise FileNotFoundError(f"Prompt markdown file not found: {prompt_path}")
    return prompt_path.read_text(encoding="utf-8").strip()


def render_prompt(relative_path: str, **values: str) -> str:
    return load_prompt_markdown(relative_path).format(**values)


def build_question_prompt(snapshot: RepoSnapshot, question: str) -> str:
    return render_prompt(
        "gemini/question.md",
        repo_full_name=snapshot.repo_full_name,
        default_branch=snapshot.default_branch,
        repo_sha=snapshot.repo_sha,
        repo_context=format_repo_context(snapshot.files),
        question=question,
    )


def build_docs_prompt(snapshot: RepoSnapshot, scope: str) -> str:
    return render_prompt(
        "gemini/docs.md",
        repo_full_name=snapshot.repo_full_name,
        scope=scope,
        repo_sha=snapshot.repo_sha,
        repo_context=format_repo_context(snapshot.files),
    )


def build_diff_prompt(repo_full_name: str, diff: str, event_type: str, title: str) -> str:
    return render_prompt(
        "gemini/diff.md",
        repo_full_name=repo_full_name,
        event_type=event_type,
        title=title,
        diff=diff,
    )


def build_requirement_research_prompt(repo_url: str, requirement: str) -> str:
    return render_prompt(
        "gemini/requirement_research.md",
        repo_url=repo_url,
        requirement=requirement,
    )


def build_requirement_plan_prompt(
    snapshot: RepoSnapshot, requirement: str, research_notes: str
) -> str:
    return render_prompt(
        "gemini/requirement_plan.md",
        repo_full_name=snapshot.repo_full_name,
        repo_sha=snapshot.repo_sha,
        requirement=requirement,
        research_notes=research_notes,
    )


def build_patch_prompt(
    snapshot: RepoSnapshot, requirement: str, plan: RequirementPlan, files: list[RepoFile]
) -> str:
    return render_prompt(
        "gemini/patch.md",
        repo_full_name=snapshot.repo_full_name,
        repo_sha=snapshot.repo_sha,
        requirement=requirement,
        plan_summary=plan.summary,
        files_to_change=", ".join(plan.files_to_change) or "none provided",
        test_plan="; ".join(plan.test_plan) or "none",
        rationale=plan.rationale,
        repo_context=format_repo_context(files),
    )


def build_file_selection_prompt(repo_map: RepoMap, task: str) -> str:
    return render_prompt(
        "gemini/file_selection.md",
        repo_full_name=repo_map.repo_full_name,
        default_branch=repo_map.default_branch,
        repo_sha=repo_map.repo_sha,
        total_files=str(repo_map.total_files),
        task=task,
        repo_map=format_repo_map(repo_map.files),
    )


def build_intent_classification_prompt(
    *,
    user_request: str,
    repo_url: str | None,
    active_flow: str | None,
) -> str:
    return render_prompt(
        "gemini/intent_classification.md",
        user_request=user_request,
        repo_url=repo_url or "none",
        active_flow=active_flow or "none",
    )


def build_task_creator_context_prompt(
    *,
    user_request: str,
    repo_full_name: str,
    repo_sha: str,
    repo_context: str,
) -> str:
    return render_prompt(
        "gemini/task_creator_context.md",
        user_request=user_request,
        repo_full_name=repo_full_name,
        repo_sha=repo_sha,
        repo_context=repo_context,
    )


def build_task_creator_no_repo_prompt(user_request: str) -> str:
    return render_prompt(
        "gemini/task_creator_context.md",
        user_request=user_request,
        repo_full_name="No repository connected",
        repo_sha="n/a",
        repo_context="No repository context is available for this conversation.",
    )


def build_task_creator_turn_prompt(
    *,
    feature_request: str,
    user_message: str,
    current_state: TaskCreatorState,
) -> str:
    return render_prompt(
        "gemini/task_creator_next_turn.md",
        feature_request=feature_request,
        user_message=user_message,
        current_state=current_state.model_dump_json(indent=2),
    )


def build_jira_ticket_draft_prompt(state: TaskCreatorState) -> str:
    return render_prompt(
        "gemini/jira_ticket_draft.md",
        task_creator_state=state.model_dump_json(indent=2),
    )


def get_seeded_prompts(repo_full_name: str) -> list[str]:
    relative_path = f"seeded_repos/{_seeded_prompt_filename(repo_full_name)}"
    prompt_path = PROMPTS_DIR / relative_path
    if not prompt_path.is_file():
        return []
    return _parse_markdown_list(load_prompt_markdown(relative_path))


def _seeded_prompt_filename(repo_full_name: str) -> str:
    normalized = repo_full_name.replace("/", "__")
    safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", normalized)
    return f"{safe_name}.md"


def _parse_markdown_list(markdown: str) -> list[str]:
    items: list[str] = []
    for line in markdown.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped.startswith("- "):
            items.append(stripped[2:].strip())
            continue
        match = re.match(r"\d+\.\s+(.*)", stripped)
        if match:
            items.append(match.group(1).strip())
    return items
