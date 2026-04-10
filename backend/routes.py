"""
Aline AI Core API routes.
"""

from __future__ import annotations

import base64
import json

from fastapi import APIRouter, File, Header, HTTPException, Query, Request, UploadFile

from chat_orchestrator import bridge_adk_service
from config import settings
from gemini_service import gemini_service
from github_service import github_service
from jira_service import jira_service
from models import (
    AudioTranscriptionRequest,
    AudioTranscriptionResponse,
    ChatRequest,
    ChatResponse,
    DocsRequest,
    DocsResponse,
    EventsResponse,
    HealthResponse,
    PRFromBranchesRequest,
    PRFromBranchesResponse,
    JiraIssueCreateRequest,
    JiraIssueCreateResponse,
    QuestionRequest,
    QuestionResponse,
    RepoConnectRequest,
    RepoConnectResponse,
    RequirementRequest,
    RequirementResponse,
    WebhookResponse,
)
from pr_service import pr_service
from pr_from_branches_service import (
    MergeConflictError,
    MergeabilityUnknownError,
    create_pr_from_branches,
)
from prompt_service import get_seeded_prompts
from request_parsing import extract_repo_url
from repo_service import repo_service
from store import add_event, list_events, mark_delivery_seen
from webhook_service import webhook_service

router = APIRouter(prefix="/api")


def _handle_error(exc: Exception) -> None:
    if isinstance(exc, HTTPException):
        raise exc
    if isinstance(exc, ValueError):
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if isinstance(exc, PermissionError):
        raise HTTPException(status_code=401, detail=str(exc)) from exc
    raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.get("/health", response_model=HealthResponse)
async def healthcheck():
    return HealthResponse(
        status="ok",
        gemini_configured=gemini_service.configured,
        github_write_enabled=github_service.can_submit_changes(settings.target_demo_repo),
        jira_mcp_configured=jira_service.configured,
        target_demo_repo=settings.target_demo_repo,
    )


@router.post("/repos/connect", response_model=RepoConnectResponse)
async def connect_repo(req: RepoConnectRequest):
    try:
        snapshot = github_service.get_repo_snapshot(req.repo_url, branch=req.branch)
        workspace = repo_service.sync_workspace(snapshot)
        branches = github_service.list_branches(req.repo_url)
        seeded_prompts = get_seeded_prompts(workspace.repo_full_name)
        return RepoConnectResponse(
            workspace=workspace,
            seeded_prompts=seeded_prompts,
            branches=branches,
        )
    except Exception as exc:
        _handle_error(exc)


@router.get("/events", response_model=EventsResponse)
async def get_events(repo_url: str = Query(...)):
    try:
        repo_full_name = github_service.parse_repo_url(repo_url)
        return EventsResponse(events=list_events(repo_full_name))
    except Exception as exc:
        _handle_error(exc)


@router.post("/questions", response_model=QuestionResponse)
async def ask_question(req: QuestionRequest):
    try:
        snapshot = github_service.get_repo_snapshot(req.repo_url, branch=req.branch)
        repo_service.sync_workspace(snapshot)
        result = gemini_service.answer_question(snapshot, req.question)
        return QuestionResponse(
            answer=result.answer,
            citations=result.citations,
            repo_sha=snapshot.repo_sha,
        )
    except Exception as exc:
        _handle_error(exc)


@router.post("/docs", response_model=DocsResponse)
async def generate_docs(req: DocsRequest):
    try:
        snapshot = github_service.get_repo_snapshot(req.repo_url, branch=req.branch)
        repo_service.sync_workspace(snapshot)
        result = gemini_service.generate_docs(snapshot, req.scope)
        return DocsResponse(
            markdown=result.markdown,
            citations=result.citations,
            repo_sha=snapshot.repo_sha,
        )
    except Exception as exc:
        _handle_error(exc)


@router.post("/audio/transcribe", response_model=AudioTranscriptionResponse)
async def transcribe_audio(req: AudioTranscriptionRequest):
    try:
        audio_bytes = base64.b64decode(req.audio_base64, validate=True)
        transcript = _transcribe_audio_bytes(
            audio_bytes=audio_bytes,
            mime_type=req.mime_type,
            context=req.context,
        )
        return AudioTranscriptionResponse(transcript=transcript)
    except Exception as exc:
        _handle_error(exc)


def _transcribe_audio_bytes(*, audio_bytes: bytes, mime_type: str, context: str = "") -> str:
    return gemini_service.transcribe_audio(
        audio_bytes=audio_bytes,
        mime_type=mime_type,
        context=context,
    )


@router.post("/transcribe")
async def transcribe_audio_upload(audio: UploadFile = File(...)):
    audio_bytes = await audio.read()
    if len(audio_bytes) == 0:
        raise HTTPException(status_code=400, detail="Empty audio file")
    if len(audio_bytes) > 10 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Audio file too large (max 10MB)")
    try:
        text = _transcribe_audio_bytes(
            audio_bytes=audio_bytes,
            mime_type=audio.content_type or "audio/webm",
        )
        return {"text": text}
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.post("/requirements", response_model=RequirementResponse)
async def submit_requirement(req: RequirementRequest):
    try:
        if not github_service.can_submit_changes(req.repo_url):
            raise PermissionError(
                "The configured GitHub token cannot submit changes for this repository. "
                "Use a writable repo or a public repo that can be forked."
            )
        github_service.prepare_repo_for_changes(req.repo_url)
        snapshot = github_service.get_repo_snapshot(req.repo_url, branch=req.branch)
        workspace = repo_service.sync_workspace(snapshot)
        plan = gemini_service.plan_requirement(snapshot, req.requirement, github_service)
        candidate_paths = plan.files_to_change or [file.path for file in snapshot.files]
        current_files = github_service.get_file_contents(
            req.repo_url,
            candidate_paths,
            ref=workspace.last_seen_sha,
        )
        patch_set = gemini_service.generate_patch_set(
            snapshot=snapshot,
            requirement=req.requirement,
            plan=plan,
            files=current_files or snapshot.files,
        )
        return pr_service.create_requirement_pull_request(
            snapshot=snapshot,
            requirement=req.requirement,
            plan=plan,
            patch_set=patch_set,
        )
    except Exception as exc:
        _handle_error(exc)


@router.post("/pull-requests/from-branches", response_model=PRFromBranchesResponse)
async def create_pr_from_branches_route(req: PRFromBranchesRequest):
    try:
        pr_url = create_pr_from_branches(
            repo_url=req.repo_url,
            base_branch=req.base_branch,
            head_branch=req.head_branch,
            title=req.title,
            body=req.body,
            draft=req.draft,
            head_repo_url=req.head_repo_url,
            allow_conflicts=req.allow_conflicts,
            mergeable_timeout_seconds=req.mergeable_timeout_seconds,
            mergeable_poll_interval_seconds=req.mergeable_poll_interval_seconds,
        )
        return PRFromBranchesResponse(pr_url=pr_url)
    except MergeConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except MergeabilityUnknownError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        _handle_error(exc)


@router.post("/jira/issues", response_model=JiraIssueCreateResponse)
async def create_jira_issue(req: JiraIssueCreateRequest):
    try:
        return await jira_service.create_issue(req)
    except Exception as exc:
        _handle_error(exc)

@router.post("/chat", response_model=ChatResponse)
async def chat(req: ChatRequest):
    try:
        extracted_repo_url = extract_repo_url(req.message)
        return await bridge_adk_service.chat(
            message=req.message,
            repo_url=extracted_repo_url or req.repo_url,
            branch=req.branch,
            is_followup=req.is_followup,
        )
    except Exception as exc:
        if isinstance(exc, HTTPException):
            raise exc
        return ChatResponse(
            reply=f"An error occurred: {exc}",
            intent="error",
        )


@router.post("/github/webhook", response_model=WebhookResponse)
async def receive_github_webhook(
    request: Request,
    x_github_event: str = Header(default="unknown"),
    x_github_delivery: str = Header(default=""),
    x_hub_signature_256: str | None = Header(default=None),
):
    body = await request.body()

    if not github_service.verify_webhook_signature(body, x_hub_signature_256):
        raise HTTPException(status_code=401, detail="Invalid webhook signature.")

    if x_github_delivery and not mark_delivery_seen(x_github_delivery):
        return WebhookResponse(accepted=True, event=x_github_event, created_event=False)

    payload = json.loads(body.decode("utf-8"))
    event = webhook_service.build_event(x_github_event, payload)
    if event:
        add_event(event)

    return WebhookResponse(
        accepted=True,
        event=x_github_event,
        created_event=event is not None,
    )
