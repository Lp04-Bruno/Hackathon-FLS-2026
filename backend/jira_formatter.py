from __future__ import annotations

import re

from models import TaskCreatorState

VALID_JIRA_ISSUE_TYPES = {"Task", "Story", "Bug", "Spike", "Sub-task"}


def normalize_jira_text(value: str) -> str:
    cleaned = (value or "").replace("\\r\\n", "\n").replace("\\n", "\n").replace("\r\n", "\n")
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def compact_text(value: str) -> str:
    return re.sub(r"\s+", " ", (value or "").strip())


def trim_list(items: list[str], limit: int) -> list[str]:
    cleaned = [compact_text(item) for item in items if compact_text(item)]
    return cleaned[:limit]


def append_section(lines: list[str], title: str, bullets: list[str], fallback: str | None = None) -> None:
    cleaned_bullets = [compact_text(item) for item in bullets if compact_text(item)]
    if not cleaned_bullets and fallback:
        cleaned_bullets = [fallback]
    if not cleaned_bullets:
        return
    if lines:
        lines.append("")
    lines.append(title)
    lines.extend(f"- {item}" for item in cleaned_bullets)


def extract_target_area(state: TaskCreatorState, ticket_index: int = 0) -> str:
    if ticket_index < len(state.ticket_candidates):
        candidate_summary = compact_text(state.ticket_candidates[ticket_index].summary)
        if candidate_summary:
            return candidate_summary
    for insight in state.repo_insights:
        summary = compact_text(insight.summary)
        if summary:
            return summary
    return ""


def infer_issue_type(state: TaskCreatorState, summary: str, ticket_index: int = 0, draft_issue_type: str | None = None) -> str:
    cleaned_draft = compact_text(draft_issue_type or "")
    candidate_text = ""
    if ticket_index < len(state.ticket_candidates):
        candidate = state.ticket_candidates[ticket_index]
        candidate_text = " ".join(
            filter(
                None,
                [
                    compact_text(candidate.title),
                    compact_text(candidate.summary),
                    compact_text(candidate.owner_hint),
                    compact_text(getattr(candidate, "issue_type", "")),
                ],
            )
        )

    normalized = " ".join(
        filter(
            None,
            [
                compact_text(summary),
                compact_text(state.refined_goal),
                compact_text(state.feature_request),
                candidate_text,
            ],
        )
    ).lower()

    inferred = "Task"
    if any(marker in normalized for marker in ("bug", "fix", "broken", "failure", "failing", "regression", "error")):
        inferred = "Bug"
    elif any(marker in normalized for marker in ("spike", "research", "investigate", "explore", "feasibility", "prototype")):
        inferred = "Spike"
    elif any(marker in normalized for marker in ("sub-task", "subtask", "child task", "follow-up task")):
        inferred = "Sub-task"
    elif any(marker in normalized for marker in ("feature", "implement", "create", "add support", "new flow", "new endpoint", "customer", "user")):
        inferred = "Story"

    if cleaned_draft in VALID_JIRA_ISSUE_TYPES and cleaned_draft != "Task":
        return cleaned_draft
    if inferred != "Task":
        return inferred
    if cleaned_draft in VALID_JIRA_ISSUE_TYPES:
        return cleaned_draft
    return "Task"


def build_jira_description_from_state(state: TaskCreatorState, ticket_index: int = 0) -> str:
    goal = state.refined_goal or state.feature_request or "Implement the refined request from the Aline AI Core conversation."
    target_area = extract_target_area(state, ticket_index)
    readiness_note = "Ready for implementation" if state.readiness.ready_for_ticket else "Needs refinement assumptions"
    lines: list[str] = ["Developer Handoff"]

    overview = [
        f"Project: {state.jira_project_key or 'Configured Jira project'}",
        f"Feature: {goal}",
        f"Phase: {compact_text(state.phase or 'delivery')}",
        f"Status: {readiness_note}",
    ]
    conversation_summary = compact_text(state.conversation_summary)
    if conversation_summary:
        overview.append(f"Business Context: {conversation_summary}")
    if target_area:
        overview.append(f"Target Area: {target_area}")
    if ticket_index < len(state.ticket_candidates):
        candidate = state.ticket_candidates[ticket_index]
        overview.append(f"Issue Type: {infer_issue_type(state, candidate.title or candidate.summary or goal, ticket_index, candidate.issue_type)}")
        if candidate.owner_hint.strip():
            overview.append(f"Owner Hint: {compact_text(candidate.owner_hint)}")
    append_section(lines, "Overview", overview)

    append_section(lines, "Requirements", trim_list(state.requirements, 8), fallback=goal)
    append_section(
        lines,
        "Acceptance Criteria",
        trim_list(state.acceptance_criteria, 8),
        fallback="Deliver the requested behavior end to end.",
    )
    append_section(lines, "API Contract Draft", trim_list(state.api_contract_draft, 8))
    append_section(lines, "Developer Test Cases", trim_list(state.test_cases, 8))
    append_section(lines, "Rollout Notes", trim_list(state.rollout_notes, 6))
    append_section(lines, "Edge-case Checklist", trim_list(state.edge_case_checklist, 8))

    implementation_notes = [
        f"{insight.title}: {insight.summary}"
        for insight in state.repo_insights[:4]
        if compact_text(insight.title) or compact_text(insight.summary)
    ]
    append_section(lines, "Implementation Notes", implementation_notes)

    risk_and_dependency_items = [f"Risk: {item}" for item in trim_list(state.risks, 6)]
    risk_and_dependency_items.extend(
        f"Dependency: {item}" for item in trim_list(state.dependencies, 6)
    )
    append_section(
        lines,
        "Risks / Dependencies",
        risk_and_dependency_items,
        fallback="No critical risks or dependencies captured.",
    )

    business_angles = []
    for perspective in state.role_perspectives[:4]:
        role = compact_text(perspective.role)
        reason = compact_text(perspective.reason)
        focus = ", ".join(trim_list(perspective.focus_areas, 4))
        if role and reason and focus:
            business_angles.append(f"{role}: {reason}. Focus on {focus}.")
        elif role and reason:
            business_angles.append(f"{role}: {reason}")
        elif role:
            business_angles.append(role)
    append_section(lines, "Business / Compliance Considerations", business_angles)

    if state.ticket_candidates and len(state.ticket_candidates) > 1:
        delivery_split = []
        for candidate_index, candidate in enumerate(state.ticket_candidates[:3]):
            parts = [compact_text(candidate.title)]
            issue_type = infer_issue_type(state, candidate.title or candidate.summary, candidate_index, candidate.issue_type)
            if issue_type:
                parts.append(f"Type: {issue_type}")
            owner_hint = compact_text(candidate.owner_hint)
            summary = compact_text(candidate.summary)
            if owner_hint:
                parts.append(f"Owner hint: {owner_hint}")
            if summary:
                parts.append(summary)
            delivery_split.append(" | ".join(part for part in parts if part))
        append_section(lines, "Suggested Delivery Split", delivery_split)

    append_section(lines, "Non-blocking Open Questions", trim_list(state.open_questions, 5))
    return normalize_jira_text("\n".join(lines))


def merge_ticket_description(state: TaskCreatorState, draft_description: str, ticket_index: int = 0) -> str:
    # Keep the final Jira formatting deterministic and stable for the hackathon demo.
    # We intentionally rely on the structured formatter here instead of appending raw
    # model prose, which previously created unstable sections like "Ticket-specific Notes".
    _ = draft_description
    return build_jira_description_from_state(state, ticket_index)
