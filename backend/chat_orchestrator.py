"""Aline AI Core chat orchestration service."""

from __future__ import annotations

from config import settings
from gemini_service import gemini_service
from github_service import github_service
from intent_fallbacks import fallback_intent, is_reset_command
from jira_formatter import (
    build_jira_description_from_state,
    compact_text,
    infer_issue_type,
    merge_ticket_description,
    trim_list,
)
from jira_service import jira_service
from models import ChatResponse, FlowArtifact, IntentClassification, JiraIssueCreateRequest, JiraTicketDraftBundle, TaskCreatorState
from pr_service import pr_service
from repo_service import repo_service
from prompt_service import get_seeded_prompts
from request_parsing import extract_project_key, extract_repo_url
from store import list_events

SMALL_REPO_THRESHOLD = 15
DEFAULT_ACTION_OPTIONS = ["Create Jira ticket(s)", "Implement and open PR"]


def _normalize_choice(value: str) -> str:
    return value.lower().strip()


def _configured_jira_project_key() -> str | None:
    return settings.jira_project_key or None


def _looks_like_generic_ticket_summary(summary: str) -> bool:
    normalized = summary.strip().lower()
    if not normalized:
        return True
    generic_markers = (
        "create a jira ticket",
        "create jira ticket",
        "jira ticket",
        "create ticket",
        "new ticket",
        "task",
    )
    return normalized in generic_markers




class BridgeAdkService:
    def __init__(self) -> None:
        self._state = self._new_state()

    @staticmethod
    def _new_state() -> dict[str, object | None]:
        return {
            "repo_url": None,
            "selected_branch": None,
            "intent": "repo_question",
            "detected_intent": None,
            "active_flow": None,
            "last_reply": None,
            "last_repo_sha": None,
            "last_citations": [],
            "last_pr_url": None,
            "last_branch_name": None,
            "last_events": None,
            "last_confidence": None,
            "last_error": None,
            "last_workspace": None,
            "last_seeded_prompts": [],
            "last_jira_issue_key": None,
            "last_jira_issue_url": None,
            "last_files_read": None,
            "last_total_files_in_repo": None,
            "last_followup": None,
            "task_creator_state": None,
            "final_artifact": None,
            "final_artifacts": [],
            "pending_jira_summary": None,
        }

    def _clear_response_state(self) -> None:
        self._state["last_reply"] = None
        self._state["last_repo_sha"] = None
        self._state["last_citations"] = []
        self._state["last_pr_url"] = None
        self._state["last_branch_name"] = None
        self._state["last_events"] = None
        self._state["last_confidence"] = None
        self._state["last_error"] = None
        self._state["last_files_read"] = None
        self._state["last_total_files_in_repo"] = None
        self._state["last_followup"] = None
        self._state["final_artifact"] = None
        self._state["final_artifacts"] = []

    def _reset_session(self, *, preserve_repo: bool = True) -> None:
        repo_url = self._state.get("repo_url") if preserve_repo else None
        selected_branch = self._state.get("selected_branch") if preserve_repo else None
        self._state = self._new_state()
        if preserve_repo and repo_url:
            self._state["repo_url"] = repo_url
            self._state["selected_branch"] = selected_branch

    def _resolve_repo_url(self, repo_url: str | None = None) -> str:
        active_repo_url = repo_url or self._state.get("repo_url")
        if not active_repo_url:
            raise ValueError(
                "I don't have a repository connected yet. "
                "Please provide a GitHub URL so I can analyze the codebase."
            )
        return str(active_repo_url)

    def _resolve_branch(self, branch: str | None = None) -> str | None:
        candidate = branch or self._state.get("selected_branch")
        return str(candidate) if candidate else None

    def _build_chat_response(self, *, fallback_reply: str = "I wasn't able to produce a response.") -> ChatResponse:
        task_creator = None
        if self._state.get("task_creator_state"):
            task_creator = TaskCreatorState.model_validate(self._state["task_creator_state"])
        final_artifact = None
        if self._state.get("final_artifact"):
            final_artifact = FlowArtifact.model_validate(self._state["final_artifact"])
        final_artifacts = [
            FlowArtifact.model_validate(item)
            for item in (self._state.get("final_artifacts") or [])
        ]
        return ChatResponse(
            reply=str(self._state.get("last_reply") or fallback_reply),
            intent=str(self._state.get("intent") or "repo_question"),
            detected_intent=str(self._state.get("detected_intent") or self._state.get("intent") or "repo_question"),
            active_flow=(str(self._state["active_flow"]) if self._state.get("active_flow") else None),
            citations=list(self._state.get("last_citations") or []),
            repo_sha=(str(self._state["last_repo_sha"]) if self._state.get("last_repo_sha") else None),
            pr_url=(str(self._state["last_pr_url"]) if self._state.get("last_pr_url") else None),
            branch_name=(str(self._state["last_branch_name"]) if self._state.get("last_branch_name") else None),
            events=self._state.get("last_events"),
            confidence=(float(self._state["last_confidence"]) if self._state.get("last_confidence") is not None else None),
            files_read=self._state.get("last_files_read"),
            total_files_in_repo=(int(self._state["last_total_files_in_repo"]) if self._state.get("last_total_files_in_repo") is not None else None),
            followup=None,
            task_creator=task_creator,
            final_artifact=final_artifact,
            final_artifacts=final_artifacts or None,
        )

    @staticmethod
    def _normalize_task_creator_state(state: TaskCreatorState, previous_count: int = 0) -> TaskCreatorState:
        state.max_questions = 5 if state.max_questions <= 0 else min(state.max_questions, 5)
        if len(state.action_options) < 2:
            state.action_options = list(DEFAULT_ACTION_OPTIONS)
        remaining = max(state.max_questions - previous_count, 0)
        if len(state.questions_pending) > 1:
            state.questions_pending = state.questions_pending[:1]
        if len(state.questions_pending) > remaining:
            state.questions_pending = state.questions_pending[:remaining]
        for question in state.questions_pending:
            if len(question.suggested_answers) > 2:
                question.suggested_answers = question.suggested_answers[:2]
        state.api_contract_draft = trim_list(state.api_contract_draft, 8)
        state.test_cases = trim_list(state.test_cases, 8)
        state.rollout_notes = trim_list(state.rollout_notes, 6)
        state.edge_case_checklist = trim_list(state.edge_case_checklist, 8)
        for index, candidate in enumerate(state.ticket_candidates):
            candidate.issue_type = infer_issue_type(
                state,
                candidate.title or candidate.summary or state.refined_goal or state.feature_request,
                index,
                candidate.issue_type,
            )
        state.questions_asked_count = min(previous_count + len(state.questions_pending), state.max_questions)
        return state

    @staticmethod
    def _format_task_creator_reply(summary: str, state: TaskCreatorState) -> str:
        lines: list[str] = []
        clean_summary = summary.strip()
        if clean_summary:
            lines.append(clean_summary)

        if state.questions_pending:
            if lines:
                lines.append("")
            question = state.questions_pending[0]
            lines.append("One quick question:")
            lines.append(f"1. {question.question}")
            if question.why_it_matters:
                why_text = question.why_it_matters.strip()
                if len(why_text) > 120:
                    why_text = why_text[:117].rstrip() + "..."
                lines.append(f"Context: {why_text}")
        elif state.readiness.ready_for_ticket:
            if lines:
                lines.append("")
            lines.append("The task is now ready for the next step.")

        if state.action_decision_required:
            if lines:
                lines.append("")
            lines.append("Please choose one final delivery option:")
            lines.append("I can either create Jira ticket(s) for the developers or implement the change and open a pull request.")
            for index, option in enumerate(state.action_options, start=1):
                lines.append(f"{index}. {option}")

        return "\n".join(lines).strip()

    def connect_repository(self, repo_url: str, branch: str | None = None) -> dict:
        self._clear_response_state()
        workspace = github_service.get_repo_workspace(repo_url, branch=branch)
        seeded_prompts = get_seeded_prompts(workspace.repo_full_name)
        self._state["repo_url"] = workspace.repo_url
        self._state["selected_branch"] = workspace.selected_branch
        self._state["intent"] = "repo_connect"
        self._state["detected_intent"] = "repo_connect"
        self._state["active_flow"] = None
        self._state["last_repo_sha"] = workspace.last_seen_sha
        self._state["last_workspace"] = workspace.model_dump(mode="json")
        self._state["last_seeded_prompts"] = seeded_prompts
        self._state["last_reply"] = (
            f"Connected to **{workspace.repo_full_name}** "
            f"(branch `{workspace.selected_branch or workspace.default_branch}`, SHA `{workspace.last_seen_sha[:7]}`)."
        )
        return {
            "status": "ok",
            "repo_full_name": workspace.repo_full_name,
            "default_branch": workspace.default_branch,
            "selected_branch": workspace.selected_branch,
            "repo_sha": workspace.last_seen_sha,
            "seeded_prompts": seeded_prompts,
        }

    def answer_codebase_question(self, question: str, *, repo_url: str | None = None, branch: str | None = None, intent: str = "repo_question") -> dict:
        self._clear_response_state()
        active_repo_url = self._resolve_repo_url(repo_url)
        selected_branch = self._resolve_branch(branch)
        repo_map = github_service.get_repo_map(active_repo_url, branch=selected_branch)

        if repo_map.total_files <= SMALL_REPO_THRESHOLD:
            selected_files = github_service.get_file_contents(
                active_repo_url,
                [file.path for file in repo_map.files],
                ref=repo_map.repo_sha,
            )
        else:
            selection = gemini_service.select_relevant_files(repo_map, question)
            selected_files = github_service.get_file_contents(
                active_repo_url,
                selection.paths,
                ref=repo_map.repo_sha,
            )

        result = gemini_service.answer_question_smart(repo_map, selected_files, question)
        files_read = [file.path for file in selected_files]
        reply = result.answer
        if result.mermaid_diagram.strip():
            diagram_title = result.diagram_title.strip() or "Process diagram"
            reply = (
                f"{reply}\n\n### {diagram_title}\n"
                f"```mermaid\n{result.mermaid_diagram.strip()}\n```"
            )
        self._state["repo_url"] = repo_map.repo_url
        self._state["intent"] = intent
        self._state["detected_intent"] = intent
        self._state["active_flow"] = None
        self._state["last_reply"] = reply
        self._state["last_repo_sha"] = repo_map.repo_sha
        self._state["last_citations"] = result.citations
        self._state["last_files_read"] = files_read
        self._state["last_total_files_in_repo"] = repo_map.total_files
        return {
            "status": "ok",
            "answer": result.answer,
            "citations": result.citations,
            "repo_sha": repo_map.repo_sha,
            "files_read": files_read,
            "total_files_in_repo": repo_map.total_files,
        }

    def generate_fresh_docs(self, scope: str = "full", *, repo_url: str | None = None, branch: str | None = None) -> dict:
        self._clear_response_state()
        active_repo_url = self._resolve_repo_url(repo_url)
        selected_branch = self._resolve_branch(branch)
        repo_map = github_service.get_repo_map(active_repo_url, branch=selected_branch)

        if repo_map.total_files <= SMALL_REPO_THRESHOLD:
            selected_files = github_service.get_file_contents(
                active_repo_url,
                [file.path for file in repo_map.files],
                ref=repo_map.repo_sha,
            )
        else:
            selection = gemini_service.select_relevant_files(
                repo_map,
                f"Generate {scope} documentation for this repository",
            )
            selected_files = github_service.get_file_contents(
                active_repo_url,
                selection.paths,
                ref=repo_map.repo_sha,
            )

        result = gemini_service.generate_docs_smart(repo_map, selected_files, scope)
        files_read = [file.path for file in selected_files]
        self._state["repo_url"] = repo_map.repo_url
        self._state["intent"] = "documentation"
        self._state["detected_intent"] = "documentation"
        self._state["active_flow"] = None
        self._state["last_reply"] = result.markdown
        self._state["last_repo_sha"] = repo_map.repo_sha
        self._state["last_citations"] = result.citations
        self._state["last_files_read"] = files_read
        self._state["last_total_files_in_repo"] = repo_map.total_files
        return {
            "status": "ok",
            "markdown": result.markdown,
            "citations": result.citations,
            "repo_sha": repo_map.repo_sha,
            "files_read": files_read,
            "total_files_in_repo": repo_map.total_files,
        }

    def show_recent_changes(self, *, repo_url: str | None = None) -> dict:
        self._clear_response_state()
        active_repo_url = self._resolve_repo_url(repo_url)
        repo_full_name = github_service.parse_repo_url(active_repo_url)
        events = list_events(repo_full_name)
        serialized_events = [event.model_dump(mode="json") for event in events]
        if not serialized_events:
            reply = (
                "No timeline events found yet. Configure GitHub webhooks to send "
                "`push` and `pull_request` events to `/api/github/webhook`."
            )
        else:
            lines = ["## Recent Changes", ""]
            for event in events[:10]:
                lines.append(f"- **{event.title}** ({event.event_type}): {event.business_summary}")
            if len(events) > 10:
                lines.append("")
                lines.append(f"*...and {len(events) - 10} more events.*")
            reply = "\n".join(lines)

        self._state["repo_url"] = active_repo_url
        self._state["intent"] = "recent_changes"
        self._state["detected_intent"] = "recent_changes"
        self._state["active_flow"] = None
        self._state["last_reply"] = reply
        self._state["last_events"] = serialized_events
        return {
            "status": "ok",
            "count": len(serialized_events),
            "events": serialized_events,
        }

    async def _create_jira_issue(self, request: JiraIssueCreateRequest) -> FlowArtifact:
        result = await jira_service.create_issue(request)
        artifact = FlowArtifact(
            artifact_type="jira",
            status=result.status,
            title=request.summary,
            summary=result.message,
            project_key=request.project_key,
            issue_key=result.issue_key,
            issue_url=result.issue_url,
        )
        self._state["last_jira_issue_key"] = result.issue_key
        self._state["last_jira_issue_url"] = result.issue_url
        self._state["final_artifact"] = artifact.model_dump(mode="json")
        artifacts = list(self._state.get("final_artifacts") or [])
        artifacts.append(artifact.model_dump(mode="json"))
        self._state["final_artifacts"] = artifacts
        return artifact

    def _build_requirement_from_task_state(self, state: TaskCreatorState) -> str:
        lines = [
            f"Goal: {state.refined_goal or state.feature_request}",
            "",
        ]
        if state.requirements:
            lines.append("Requirements:")
            lines.extend(f"- {item}" for item in state.requirements)
            lines.append("")
        if state.acceptance_criteria:
            lines.append("Acceptance criteria:")
            lines.extend(f"- {item}" for item in state.acceptance_criteria)
            lines.append("")
        if state.api_contract_draft:
            lines.append("API contract draft:")
            lines.extend(f"- {item}" for item in state.api_contract_draft)
            lines.append("")
        if state.test_cases:
            lines.append("Developer test cases:")
            lines.extend(f"- {item}" for item in state.test_cases)
            lines.append("")
        if state.rollout_notes:
            lines.append("Rollout notes:")
            lines.extend(f"- {item}" for item in state.rollout_notes)
            lines.append("")
        if state.edge_case_checklist:
            lines.append("Edge-case checklist:")
            lines.extend(f"- {item}" for item in state.edge_case_checklist)
            lines.append("")
        if state.risks:
            lines.append("Risks and edge cases:")
            lines.extend(f"- {item}" for item in state.risks)
            lines.append("")
        if state.dependencies:
            lines.append("Dependencies:")
            lines.extend(f"- {item}" for item in state.dependencies)
            lines.append("")
        if state.open_questions:
            lines.append("Assumptions / non-blocking open points:")
            lines.extend(f"- {item}" for item in state.open_questions)
        return "\n".join(lines).strip()

    @staticmethod
    def _build_jira_description_from_state(state: TaskCreatorState, ticket_index: int = 0) -> str:
        return build_jira_description_from_state(state, ticket_index)

    @staticmethod
    def _merge_ticket_description(state: TaskCreatorState, draft_description: str, ticket_index: int = 0) -> str:
        return merge_ticket_description(state, draft_description, ticket_index)

    @staticmethod
    def _best_ticket_summary(state: TaskCreatorState, draft_summary: str, ticket_index: int = 0) -> str:
        cleaned = draft_summary.strip()
        if cleaned and not _looks_like_generic_ticket_summary(cleaned):
            return cleaned
        if ticket_index < len(state.ticket_candidates):
            candidate_title = state.ticket_candidates[ticket_index].title.strip()
            if candidate_title:
                return candidate_title
        return (state.refined_goal or state.feature_request or "Refined implementation task").strip()

    def _create_requirement_pr_from_task_state(self, state: TaskCreatorState) -> FlowArtifact:
        active_repo_url = self._resolve_repo_url()
        github_service.prepare_repo_for_changes(active_repo_url)
        snapshot = github_service.get_repo_snapshot(
            active_repo_url,
            branch=self._resolve_branch(),
        )
        workspace = repo_service.sync_workspace(snapshot)
        requirement = self._build_requirement_from_task_state(state)
        plan = gemini_service.plan_requirement(snapshot, requirement, github_service)
        candidate_paths = plan.files_to_change or [file.path for file in snapshot.files]
        current_files = github_service.get_file_contents(
            active_repo_url,
            candidate_paths,
            ref=workspace.last_seen_sha,
        )
        patch_set = gemini_service.generate_patch_set(
            snapshot=snapshot,
            requirement=requirement,
            plan=plan,
            files=current_files or snapshot.files,
        )
        pr_result = pr_service.create_requirement_pull_request(
            snapshot=snapshot,
            requirement=requirement,
            plan=plan,
            patch_set=patch_set,
        )
        self._state["last_pr_url"] = pr_result.pr_url
        self._state["last_branch_name"] = pr_result.branch_name
        self._state["last_repo_sha"] = pr_result.repo_sha
        self._state["last_confidence"] = pr_result.confidence
        return FlowArtifact(
            artifact_type="pull_request",
            status="ok" if pr_result.pr_url else "error",
            title=state.refined_goal or state.feature_request,
            summary=pr_result.summary,
            pr_url=pr_result.pr_url,
            branch_name=pr_result.branch_name,
        )

    def reset_chat_session(self) -> dict:
        self._reset_session(preserve_repo=True)
        self._state["intent"] = "session_reset"
        self._state["detected_intent"] = "session_reset"
        self._state["last_reply"] = "Session has been reset. How can I help you with your repository?"
        return {"status": "ok", "message": "Session reset successful."}

    @staticmethod
    def _resolve_action_choice(message: str, options: list[str]) -> str | None:
        normalized = _normalize_choice(message)
        if "jira" in normalized:
            return options[0]
        if "implement" in normalized or "pull request" in normalized or normalized == "pr":
            return options[1] if len(options) > 1 else "Implement and open PR"
        if normalized in {"1", "1."}:
            return options[0]
        if normalized in {"2", "2."} and len(options) > 1:
            return options[1]
        return None

    def _classify_intent(self, message: str) -> IntentClassification:
        repo_url = str(self._state["repo_url"]) if self._state.get("repo_url") else None
        active_flow = str(self._state["active_flow"]) if self._state.get("active_flow") else None
        try:
            return gemini_service.classify_intent(
                user_request=message,
                repo_url=repo_url,
                active_flow=active_flow,
            )
        except Exception:
            return fallback_intent(message, active_flow)

    def _load_task_creator_context(self, feature_request: str) -> tuple[TaskCreatorState, str]:
        repo_url = str(self._state["repo_url"]) if self._state.get("repo_url") else None
        branch = str(self._state["selected_branch"]) if self._state.get("selected_branch") else None
        repo_map = None
        selected_files = []
        files_read: list[str] | None = None
        if repo_url:
            repo_map = github_service.get_repo_map(repo_url, branch=branch)
            if repo_map.total_files <= SMALL_REPO_THRESHOLD:
                selected_files = github_service.get_file_contents(
                    repo_url,
                    [file.path for file in repo_map.files],
                    ref=repo_map.repo_sha,
                )
            else:
                selection = gemini_service.select_relevant_files(
                    repo_map,
                    f"Refine a feature request for implementation: {feature_request}",
                )
                selected_files = github_service.get_file_contents(
                    repo_url,
                    selection.paths,
                    ref=repo_map.repo_sha,
                )
            files_read = [file.path for file in selected_files]

        result = gemini_service.analyze_task_creator_context(
            user_request=feature_request,
            repo_map=repo_map,
            selected_files=selected_files,
        )
        task_state = self._normalize_task_creator_state(result.task_creator_state, previous_count=0)
        task_state.active = True
        task_state.feature_request = task_state.feature_request or feature_request
        task_state.repo_context_available = repo_map is not None
        task_state.jira_project_key = task_state.jira_project_key or _configured_jira_project_key()
        self._state["last_files_read"] = files_read
        self._state["last_total_files_in_repo"] = repo_map.total_files if repo_map else None
        self._state["last_repo_sha"] = repo_map.repo_sha if repo_map else None
        return task_state, self._format_task_creator_reply(result.assistant_reply, task_state)

    async def _start_task_creator_flow(self, feature_request: str) -> ChatResponse:
        self._clear_response_state()
        task_state, reply = self._load_task_creator_context(feature_request)
        self._state["intent"] = "task_creator"
        self._state["detected_intent"] = "task_creator"
        self._state["active_flow"] = "task_creator"
        self._state["task_creator_state"] = task_state.model_dump(mode="json")
        self._state["last_reply"] = reply
        return self._build_chat_response()

    async def _continue_task_creator_flow(self, user_message: str) -> ChatResponse:
        self._clear_response_state()
        current_state = TaskCreatorState.model_validate(self._state["task_creator_state"])
        current_state.jira_project_key = current_state.jira_project_key or _configured_jira_project_key()
        if current_state.action_decision_required:
            selected_action = self._resolve_action_choice(user_message, current_state.action_options)
            if current_state.selected_action == current_state.action_options[0] and current_state.jira_project_key and not selected_action:
                selected_action = current_state.action_options[0]
            if not selected_action:
                self._state["intent"] = "task_creator"
                self._state["detected_intent"] = "task_creator"
                self._state["active_flow"] = "task_creator"
                self._state["task_creator_state"] = current_state.model_dump(mode="json")
                self._state["last_reply"] = self._format_task_creator_reply(
                    "Please choose one of the two next-step options.",
                    current_state,
                )
                return self._build_chat_response()

            current_state.selected_action = selected_action
            current_state.action_decision_required = False
            if selected_action == current_state.action_options[0]:
                current_state.jira_project_key = current_state.jira_project_key or _configured_jira_project_key()
                if not current_state.jira_project_key:
                    current_state.action_decision_required = True
                    self._state["active_flow"] = "task_creator"
                    self._state["intent"] = "task_creator"
                    self._state["detected_intent"] = "task_creator"
                    self._state["task_creator_state"] = current_state.model_dump(mode="json")
                    self._state["last_reply"] = (
                        "I couldn't create Jira tickets because no default Jira project key is configured in the backend."
                    )
                    return self._build_chat_response()
                try:
                    draft_bundle: JiraTicketDraftBundle = gemini_service.build_jira_ticket_drafts(current_state)
                    artifacts: list[FlowArtifact] = []
                    for ticket_index, draft in enumerate(draft_bundle.tickets[:3]):
                        summary = self._best_ticket_summary(current_state, draft.summary, ticket_index)
                        issue_type = infer_issue_type(
                            current_state,
                            summary,
                            ticket_index,
                            draft.issue_type,
                        )
                        description = self._merge_ticket_description(
                            current_state,
                            draft.description,
                            ticket_index,
                        )
                        artifact = await self._create_jira_issue(
                            JiraIssueCreateRequest(
                                project_key=draft.project_key or current_state.jira_project_key,
                                summary=summary,
                                issue_type=issue_type,
                                description=description,
                                labels=draft.labels,
                            )
                        )
                        artifacts.append(artifact)
                    current_state.active = False
                    current_state.final_artifact = artifacts[0] if artifacts else None
                    current_state.final_artifacts = artifacts
                    self._state["active_flow"] = None
                    self._state["intent"] = "task_creator"
                    self._state["detected_intent"] = "task_creator"
                    self._state["task_creator_state"] = current_state.model_dump(mode="json")
                    created_lines = [
                        f"- **{artifact.issue_key or artifact.title}**" + (f": {artifact.issue_url}" if artifact.issue_url else "")
                        for artifact in artifacts
                    ]
                    self._state["last_reply"] = "Created Jira ticket(s):\n" + "\n".join(created_lines)
                    if current_state.final_artifact:
                        self._state["final_artifact"] = current_state.final_artifact.model_dump(mode="json")
                    return self._build_chat_response()
                except Exception as exc:
                    current_state.action_decision_required = True
                    self._state["active_flow"] = "task_creator"
                    self._state["intent"] = "task_creator"
                    self._state["detected_intent"] = "task_creator"
                    self._state["task_creator_state"] = current_state.model_dump(mode="json")
                    self._state["last_reply"] = f"I couldn't create the Jira ticket(s) yet: {exc}"
                    return self._build_chat_response()

            try:
                artifact = self._create_requirement_pr_from_task_state(current_state)
                current_state.active = False
                current_state.final_artifact = artifact
                current_state.final_artifacts = [artifact]
                self._state["active_flow"] = None
                self._state["intent"] = "task_creator"
                self._state["detected_intent"] = "task_creator"
                self._state["task_creator_state"] = current_state.model_dump(mode="json")
                self._state["final_artifact"] = artifact.model_dump(mode="json")
                self._state["final_artifacts"] = [artifact.model_dump(mode="json")]
                self._state["last_reply"] = (
                    "Implementation is complete and the pull request is ready."
                    + (f"\n\nPR: {artifact.pr_url}" if artifact.pr_url else "")
                )
                return self._build_chat_response()
            except Exception as exc:
                current_state.action_decision_required = True
                self._state["active_flow"] = "task_creator"
                self._state["intent"] = "task_creator"
                self._state["detected_intent"] = "task_creator"
                self._state["task_creator_state"] = current_state.model_dump(mode="json")
                self._state["last_reply"] = f"I couldn't create the implementation PR yet: {exc}"
                return self._build_chat_response()

        turn = gemini_service.continue_task_creator(
            feature_request=current_state.feature_request,
            user_message=user_message,
            current_state=current_state,
        )
        updated_state = self._normalize_task_creator_state(
            turn.task_creator_state,
            previous_count=current_state.questions_asked_count,
        )
        updated_state.active = True
        updated_state.feature_request = updated_state.feature_request or current_state.feature_request
        updated_state.repo_context_available = current_state.repo_context_available
        if not updated_state.repo_insights:
            updated_state.repo_insights = current_state.repo_insights
        if not updated_state.role_perspectives:
            updated_state.role_perspectives = current_state.role_perspectives
        if not updated_state.ticket_candidates:
            updated_state.ticket_candidates = current_state.ticket_candidates
        updated_state.jira_project_key = (
            updated_state.jira_project_key
            or current_state.jira_project_key
            or _configured_jira_project_key()
        )

        if updated_state.questions_asked_count >= updated_state.max_questions:
            updated_state.questions_pending = []
            if not updated_state.readiness.ready_for_ticket:
                updated_state.readiness.ready_for_ticket = True
                updated_state.readiness.missing_information = []

        if updated_state.readiness.ready_for_ticket:
            updated_state.action_decision_required = True
            updated_state.action_options = list(DEFAULT_ACTION_OPTIONS)
            updated_state.selected_action = ""
            updated_state.questions_pending = []

        reply = self._format_task_creator_reply(turn.assistant_reply, updated_state)
        self._state["active_flow"] = "task_creator"

        self._state["intent"] = "task_creator"
        self._state["detected_intent"] = "task_creator"
        self._state["task_creator_state"] = updated_state.model_dump(mode="json")
        self._state["last_reply"] = reply
        if updated_state.final_artifact:
            self._state["final_artifact"] = updated_state.final_artifact.model_dump(mode="json")
        return self._build_chat_response()

    async def _handle_direct_jira(self, classification: IntentClassification, message: str) -> ChatResponse:
        self._clear_response_state()
        project_key = classification.jira_project_key or extract_project_key(message) or _configured_jira_project_key()
        summary = classification.task_summary.strip() or message.strip()
        if not project_key:
            self._state["intent"] = "jira_ticket"
            self._state["detected_intent"] = "jira_ticket"
            self._state["active_flow"] = None
            self._state["pending_jira_summary"] = None
            self._state["last_reply"] = (
                "I couldn't create the Jira ticket because no default Jira project key is configured in the backend."
            )
            return self._build_chat_response()

        artifact = await self._create_jira_issue(
            JiraIssueCreateRequest(
                project_key=project_key,
                summary=summary,
                description=f"Requested via chat:\n\n{message.strip()}",
            )
        )
        self._state["intent"] = "jira_ticket"
        self._state["detected_intent"] = "jira_ticket"
        self._state["active_flow"] = None
        self._state["last_reply"] = (
            f"Created Jira ticket **{artifact.issue_key or artifact.title}**"
            + (f": {artifact.issue_url}" if artifact.issue_url else ".")
        )
        return self._build_chat_response()

    async def _continue_direct_jira(self, message: str) -> ChatResponse:
        project_key = extract_project_key(message) or _configured_jira_project_key()
        summary = str(self._state.get("pending_jira_summary") or "").strip() or "Follow-up Jira ticket"
        classification = IntentClassification(
            intent="jira_ticket",
            confidence=1.0,
            task_summary=summary,
            jira_project_key=project_key,
        )
        return await self._handle_direct_jira(classification, summary)

    async def chat(self, *, message: str, repo_url: str | None, branch: str | None = None, is_followup: bool = False) -> ChatResponse:
        if repo_url:
            self._state["repo_url"] = repo_url
        if branch:
            self._state["selected_branch"] = branch

        extracted_repo_url = extract_repo_url(message)
        if extracted_repo_url:
            self._state["repo_url"] = extracted_repo_url

        if is_reset_command(message):
            self.reset_chat_session()
            return self._build_chat_response()

        if self._state.get("active_flow") == "jira_ticket":
            return await self._continue_direct_jira(message)

        if self._state.get("active_flow") == "task_creator":
            current_task_state = TaskCreatorState.model_validate(self._state["task_creator_state"])
            classification = self._classify_intent(message)
            if classification.intent in {"repo_connect", "session_reset"}:
                self._state["active_flow"] = None
            elif current_task_state.action_decision_required:
                return await self._continue_task_creator_flow(message)
            elif not is_followup and classification.intent != "task_creator" and classification.confidence >= 0.8:
                self._state["active_flow"] = None
            else:
                return await self._continue_task_creator_flow(message)

        classification = self._classify_intent(message)
        self._state["detected_intent"] = classification.intent
        self._state["last_confidence"] = classification.confidence

        if classification.intent == "jira_ticket" and self._state.get("task_creator_state"):
            task_state = TaskCreatorState.model_validate(self._state["task_creator_state"])
            if task_state.active or task_state.action_decision_required or task_state.readiness.ready_for_ticket:
                self._state["active_flow"] = "task_creator"
                return await self._continue_task_creator_flow(message)

        if classification.intent == "repo_connect":
            repo_to_connect = classification.repo_url or extracted_repo_url
            if not repo_to_connect:
                self._clear_response_state()
                self._state["intent"] = "repo_connect"
                self._state["detected_intent"] = "repo_connect"
                self._state["last_reply"] = "Please provide the GitHub repository URL you want me to connect."
                return self._build_chat_response()
            self.connect_repository(repo_to_connect, branch=self._resolve_branch())
            return self._build_chat_response()

        if classification.intent == "task_creator":
            return await self._start_task_creator_flow(classification.task_summary or message)

        if classification.intent == "documentation":
            try:
                self.generate_fresh_docs(scope=classification.scope or "full", branch=self._resolve_branch())
                return self._build_chat_response()
            except Exception as exc:
                self._clear_response_state()
                self._state["intent"] = "documentation"
                self._state["detected_intent"] = "documentation"
                self._state["last_reply"] = str(exc)
                return self._build_chat_response()

        if classification.intent == "recent_changes":
            try:
                self.show_recent_changes()
                return self._build_chat_response()
            except Exception as exc:
                self._clear_response_state()
                self._state["intent"] = "recent_changes"
                self._state["detected_intent"] = "recent_changes"
                self._state["last_reply"] = str(exc)
                return self._build_chat_response()

        if classification.intent == "jira_ticket":
            return await self._handle_direct_jira(classification, message)

        if classification.intent == "session_reset":
            self.reset_chat_session()
            return self._build_chat_response()

        try:
            self.answer_codebase_question(
                message,
                branch=self._resolve_branch(),
                intent="code_explanation" if classification.intent == "code_explanation" else "repo_question",
            )
            return self._build_chat_response()
        except Exception as exc:
            self._clear_response_state()
            self._state["intent"] = classification.intent
            self._state["detected_intent"] = classification.intent
            self._state["last_reply"] = str(exc)
            return self._build_chat_response()


bridge_adk_service = BridgeAdkService()
