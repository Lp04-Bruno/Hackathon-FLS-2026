"""
Aline AI Core data models and API contracts.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class RepoFile(BaseModel):
    path: str
    content: str


class RepoFilePreview(BaseModel):
    path: str
    size: int = 0
    preview: str = ""  # first N lines


class RepoMap(BaseModel):
    repo_url: str
    repo_full_name: str
    default_branch: str
    selected_branch: str | None = None
    repo_sha: str
    files: list[RepoFilePreview]
    total_files: int = 0
    truncated: bool = False


class FileSelection(BaseModel):
    paths: list[str]
    reasoning: str = ""


class RepoSnapshot(BaseModel):
    repo_url: str
    repo_full_name: str
    default_branch: str
    selected_branch: str | None = None
    repo_sha: str
    files: list[RepoFile]
    truncated: bool = False


class RepoWorkspace(BaseModel):
    repo_url: str
    repo_full_name: str
    default_branch: str
    selected_branch: str | None = None
    last_seen_sha: str
    connected_at: datetime
    latest_event_at: datetime | None = None
    latest_event_title: str | None = None


class RepoConnectRequest(BaseModel):
    repo_url: str
    branch: str | None = None


class RepoConnectResponse(BaseModel):
    workspace: RepoWorkspace
    seeded_prompts: list[str] = Field(default_factory=list)
    branches: list[str] = Field(default_factory=list)


class QuestionRequest(BaseModel):
    repo_url: str
    question: str
    branch: str | None = None


class QuestionResponse(BaseModel):
    answer: str
    citations: list[str] = Field(default_factory=list)
    repo_sha: str


class DocsRequest(BaseModel):
    repo_url: str
    scope: str = "full"
    branch: str | None = None


class DocsResponse(BaseModel):
    markdown: str
    citations: list[str] = Field(default_factory=list)
    repo_sha: str


class AudioTranscriptionRequest(BaseModel):
    audio_base64: str
    mime_type: str = "audio/webm"
    context: str = ""


class AudioTranscriptionResponse(BaseModel):
    transcript: str


class RequirementRequest(BaseModel):
    repo_url: str
    requirement: str
    branch: str | None = None


class RequirementResponse(BaseModel):
    summary: str
    files_to_change: list[str] = Field(default_factory=list)
    test_plan: list[str] = Field(default_factory=list)
    pr_url: str | None = None
    repo_sha: str
    confidence: float = Field(ge=0.0, le=1.0)
    branch_name: str | None = None


class JiraIssueCreateRequest(BaseModel):
    project_key: str
    summary: str
    issue_type: str = "Task"
    description: str = ""
    assignee: str | None = None
    components: list[str] = Field(default_factory=list)
    labels: list[str] = Field(default_factory=list)
    parent: str | None = None
    epic_key: str | None = None
    additional_fields: dict[str, Any] = Field(default_factory=dict)


class JiraIssueCreateResponse(BaseModel):
    status: str = "ok"
    message: str
    issue_key: str | None = None
    issue_url: str | None = None


class TimelineEvent(BaseModel):
    repo_full_name: str
    event_type: str
    title: str
    business_summary: str
    sha_or_pr: str
    created_at: datetime


class EventsResponse(BaseModel):
    events: list[TimelineEvent] = Field(default_factory=list)


class HealthResponse(BaseModel):
    status: str
    gemini_configured: bool
    github_write_enabled: bool
    jira_mcp_configured: bool
    target_demo_repo: str


class WebhookResponse(BaseModel):
    accepted: bool
    event: str
    created_event: bool = False


class QuestionAnalysis(BaseModel):
    answer: str
    citations: list[str] = Field(default_factory=list)
    mermaid_diagram: str = ""
    diagram_title: str = ""


class DocsAnalysis(BaseModel):
    markdown: str
    citations: list[str] = Field(default_factory=list)


class DiffAnalysis(BaseModel):
    title: str
    business_summary: str


class RequirementPlan(BaseModel):
    summary: str
    files_to_change: list[str] = Field(default_factory=list)
    test_plan: list[str] = Field(default_factory=list)
    rationale: str


class FilePatch(BaseModel):
    path: str
    content: str
    change_summary: str


class RequirementPatchSet(BaseModel):
    summary: str
    confidence: float = Field(ge=0.0, le=1.0)
    test_plan: list[str] = Field(default_factory=list)
    files: list[FilePatch] = Field(default_factory=list)


class IntentClassification(BaseModel):
    intent: str
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    rationale: str = ""
    scope: str = ""
    task_summary: str = ""
    jira_project_key: str | None = None
    repo_url: str | None = None


class ClarificationOption(BaseModel):
    question: str
    options: list[str]
    id: str


class FollowUpData(BaseModel):
    clarifications: list[ClarificationOption]
    original_message: str


class RepoInsight(BaseModel):
    title: str
    summary: str
    relevant_files: list[str] = Field(default_factory=list)


class RolePerspective(BaseModel):
    role: str
    reason: str
    focus_areas: list[str] = Field(default_factory=list)


class TaskCreatorQuestion(BaseModel):
    id: str
    question: str
    why_it_matters: str = ""
    perspective: str = ""
    suggested_answers: list[str] = Field(default_factory=list)
    custom_placeholder: str = "Type your answer"


class TaskCreatorReadiness(BaseModel):
    score: float = Field(default=0.0, ge=0.0, le=1.0)
    ready_for_ticket: bool = False
    missing_information: list[str] = Field(default_factory=list)
    blockers: list[str] = Field(default_factory=list)


class FlowArtifact(BaseModel):
    artifact_type: str
    status: str
    title: str = ""
    summary: str = ""
    project_key: str | None = None
    issue_key: str | None = None
    issue_url: str | None = None
    pr_url: str | None = None
    branch_name: str | None = None


class TicketCandidate(BaseModel):
    title: str
    summary: str = ""
    owner_hint: str = ""
    issue_type: str = "Task"
    labels: list[str] = Field(default_factory=list)


class TaskCreatorState(BaseModel):
    active: bool = False
    phase: str = "discovery"
    feature_request: str = ""
    refined_goal: str = ""
    conversation_summary: str = ""
    repo_context_available: bool = False
    repo_insights: list[RepoInsight] = Field(default_factory=list)
    role_perspectives: list[RolePerspective] = Field(default_factory=list)
    requirements: list[str] = Field(default_factory=list)
    acceptance_criteria: list[str] = Field(default_factory=list)
    api_contract_draft: list[str] = Field(default_factory=list)
    test_cases: list[str] = Field(default_factory=list)
    rollout_notes: list[str] = Field(default_factory=list)
    edge_case_checklist: list[str] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)
    dependencies: list[str] = Field(default_factory=list)
    open_questions: list[str] = Field(default_factory=list)
    questions_pending: list[TaskCreatorQuestion] = Field(default_factory=list)
    questions_asked_count: int = 0
    max_questions: int = 5
    readiness: TaskCreatorReadiness = Field(default_factory=TaskCreatorReadiness)
    jira_project_key: str | None = None
    ticket_candidates: list[TicketCandidate] = Field(default_factory=list)
    action_decision_required: bool = False
    action_options: list[str] = Field(default_factory=lambda: ["Create Jira ticket(s)", "Implement and open PR"])
    selected_action: str = ""
    final_artifact: FlowArtifact | None = None
    final_artifacts: list[FlowArtifact] = Field(default_factory=list)


class TaskCreatorContextResult(BaseModel):
    assistant_reply: str
    task_creator_state: TaskCreatorState


class TaskCreatorTurnResult(BaseModel):
    assistant_reply: str
    task_creator_state: TaskCreatorState


class JiraTicketDraft(BaseModel):
    project_key: str
    summary: str
    description: str
    issue_type: str = "Task"
    labels: list[str] = Field(default_factory=list)


class JiraTicketDraftBundle(BaseModel):
    tickets: list[JiraTicketDraft] = Field(default_factory=list)


class ChatRequest(BaseModel):
    repo_url: str | None = None
    branch: str | None = None
    message: str
    is_followup: bool = False


class ChatResponse(BaseModel):
    reply: str
    intent: str
    detected_intent: str | None = None
    active_flow: str | None = None
    citations: list[str] = Field(default_factory=list)
    repo_sha: str | None = None
    pr_url: str | None = None
    branch_name: str | None = None
    events: list[dict] | None = None
    confidence: float | None = None
    files_read: list[str] | None = None
    total_files_in_repo: int | None = None
    followup: FollowUpData | None = None
    task_creator: TaskCreatorState | None = None
    final_artifact: FlowArtifact | None = None
    final_artifacts: list[FlowArtifact] | None = None


class PRFromBranchesRequest(BaseModel):
    repo_url: str
    base_branch: str
    head_branch: str
    title: str
    body: str | None = None
    draft: bool = True
    head_repo_url: str | None = None
    allow_conflicts: bool = False
    mergeable_timeout_seconds: int = 12
    mergeable_poll_interval_seconds: float = 0.5


class PRFromBranchesResponse(BaseModel):
    pr_url: str
