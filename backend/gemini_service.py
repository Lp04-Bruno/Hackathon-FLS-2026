"""
Gemini-powered generation and analysis workflows.
"""

from __future__ import annotations

import hashlib
import io
import time
from typing import Any

from config import settings
from models import (
    DiffAnalysis,
    DocsAnalysis,
    FileSelection,
    IntentClassification,
    JiraTicketDraftBundle,
    QuestionAnalysis,
    RepoFile,
    RepoMap,
    RepoSnapshot,
    RequirementPatchSet,
    RequirementPlan,
    TaskCreatorContextResult,
    TaskCreatorState,
    TaskCreatorTurnResult,
)
from prompt_service import (
    build_diff_prompt,
    build_docs_prompt,
    build_file_selection_prompt,
    build_intent_classification_prompt,
    build_jira_ticket_draft_prompt,
    build_patch_prompt,
    build_question_prompt,
    build_requirement_plan_prompt,
    build_requirement_research_prompt,
    build_task_creator_context_prompt,
    build_task_creator_no_repo_prompt,
    build_task_creator_turn_prompt,
    format_repo_context,
)

try:
    from google import genai
    from google.genai import types
except ImportError:  # pragma: no cover - runtime fallback
    genai = None
    types = None


_STRUCTURED_CACHE_TTL_SECONDS = 30 * 60
_STRUCTURED_RESULT_CACHE: dict[str, tuple[float, Any]] = {}


def _hash_cache_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()[:20]


def _copy_cached_value(value: Any) -> Any:
    if hasattr(value, "model_copy"):
        return value.model_copy(deep=True)
    return value


class GeminiService:
    def __init__(self) -> None:
        self._client = None

    @property
    def configured(self) -> bool:
        return bool(settings.gemini_api_key)

    def _get_client(self):
        if not settings.gemini_api_key:
            raise RuntimeError("GEMINI_API_KEY is not configured.")
        if genai is None:
            raise RuntimeError(
                "google-genai is not installed. Add it to the backend environment."
            )
        if types is None:
            raise RuntimeError(
                "google-genai types are unavailable. Reinstall the google-genai package."
            )
        if self._client is None:
            self._client = genai.Client(api_key=settings.gemini_api_key)
        return self._client

    def clear_caches(self) -> None:
        _STRUCTURED_RESULT_CACHE.clear()

    def _get_cached_structured(self, cache_key: str) -> Any | None:
        cached = _STRUCTURED_RESULT_CACHE.get(cache_key)
        if not cached:
            return None
        created_at, value = cached
        if (time.time() - created_at) > _STRUCTURED_CACHE_TTL_SECONDS:
            _STRUCTURED_RESULT_CACHE.pop(cache_key, None)
            return None
        return _copy_cached_value(value)

    def _store_cached_structured(self, cache_key: str, value: Any) -> Any:
        _STRUCTURED_RESULT_CACHE[cache_key] = (time.time(), _copy_cached_value(value))
        return _copy_cached_value(value)

    @staticmethod
    def _paths_signature(files: list[RepoFile]) -> str:
        if not files:
            return "no-files"
        joined = "||".join(file.path for file in files)
        return _hash_cache_text(joined)

    def _call_text(
        self,
        *,
        model: str,
        prompt: str,
        tools: list[Any] | None = None,
    ) -> str:
        client = self._get_client()
        config = types.GenerateContentConfig(
            temperature=1.0,
            tools=tools or None,
            # thinkingConfig=types.ThinkingConfig(thinkingLevel="medium"),
        )
        response = client.models.generate_content(
            model=model,
            contents=prompt,
            config=config,
        )
        text = (getattr(response, "text", None) or "").strip()
        if not text:
            raise RuntimeError("Gemini returned an empty response.")
        return text

    def _call_structured(self, *, model: str, prompt: str, schema: type[Any]) -> Any:
        client = self._get_client()
        response = client.models.generate_content(
            model=model,
            contents=prompt,
            config=types.GenerateContentConfig(
                temperature=1.0,
                responseMimeType="application/json",
                responseJsonSchema=schema.model_json_schema(),
            ),
        )
        raw_text = (getattr(response, "text", None) or "").strip()
        if not raw_text:
            raise RuntimeError("Gemini returned an empty structured response.")
        result = schema.model_validate_json(raw_text)
        # Fix: Gemini structured output sometimes strips newlines from markdown.
        # Only fix when the entire response has NO newlines (all on one line).
        import re
        for field_name in ("markdown", "answer"):
            val = getattr(result, field_name, None)
            if not isinstance(val, str) or not val:
                continue
            if "\n" in val:
                # Has newlines but might still miss one after a header on the same line
                # e.g. "# Overview Some text" → "# Overview\nSome text"
                val = re.sub(r"(^#{1,3}\s\S+)\s", r"\1\n", val, count=1)
                val = re.sub(r"(\n#{1,3}\s\S+)\s", r"\1\n", val)
                setattr(result, field_name, val)
                continue
            # Entire response is one line — inject newlines before headers and list items
            val = re.sub(r"\s*(#{1,3}\s)", r"\n\n\1", val)
            val = re.sub(r"\s*(- \*\*)", r"\n\1", val)
            val = re.sub(r"\s*(\*\s\*\*)", r"\n\1", val)
            setattr(result, field_name, val.strip())
        return result

    def select_relevant_files(self, repo_map: RepoMap, task: str) -> FileSelection:
        """Pass 1 (Map): LLM picks which files to read based on the repo map."""
        cache_key = (
            f"file-selection:{settings.gemini_fast_model}:"
            f"{repo_map.repo_full_name}:{repo_map.repo_sha}:{_hash_cache_text(task.strip())}"
        )
        cached = self._get_cached_structured(cache_key)
        if cached is not None:
            return cached
        result = self._call_structured(
            model=settings.gemini_fast_model,
            prompt=build_file_selection_prompt(repo_map, task),
            schema=FileSelection,
        )
        return self._store_cached_structured(cache_key, result)

    def answer_question(self, snapshot: RepoSnapshot, question: str) -> QuestionAnalysis:
        return self._call_structured(
            model=settings.gemini_fast_model,
            prompt=build_question_prompt(snapshot, question),
            schema=QuestionAnalysis,
        )

    def answer_question_smart(
        self,
        repo_map: RepoMap,
        selected_files: list[RepoFile],
        question: str,
    ) -> QuestionAnalysis:
        """Pass 2 (Zoom): answer using only the selected files."""
        cache_key = (
            f"repo-question:{settings.gemini_fast_model}:"
            f"{repo_map.repo_full_name}:{repo_map.repo_sha}:"
            f"{self._paths_signature(selected_files)}:{_hash_cache_text(question.strip())}"
        )
        cached = self._get_cached_structured(cache_key)
        if cached is not None:
            return cached
        smart_snapshot = RepoSnapshot(
            repo_url=repo_map.repo_url,
            repo_full_name=repo_map.repo_full_name,
            default_branch=repo_map.default_branch,
            repo_sha=repo_map.repo_sha,
            files=selected_files,
            truncated=False,
        )
        result = self._call_structured(
            model=settings.gemini_fast_model,
            prompt=build_question_prompt(smart_snapshot, question),
            schema=QuestionAnalysis,
        )
        return self._store_cached_structured(cache_key, result)

    def generate_docs(self, snapshot: RepoSnapshot, scope: str) -> DocsAnalysis:
        return self._call_structured(
            model=settings.gemini_fast_model,
            prompt=build_docs_prompt(snapshot, scope),
            schema=DocsAnalysis,
        )

    def generate_docs_smart(
        self,
        repo_map: RepoMap,
        selected_files: list[RepoFile],
        scope: str,
    ) -> DocsAnalysis:
        """Pass 2 (Zoom): generate docs using only the selected files."""
        cache_key = (
            f"docs:{settings.gemini_fast_model}:"
            f"{repo_map.repo_full_name}:{repo_map.repo_sha}:"
            f"{self._paths_signature(selected_files)}:{_hash_cache_text(scope.strip())}"
        )
        cached = self._get_cached_structured(cache_key)
        if cached is not None:
            return cached
        smart_snapshot = RepoSnapshot(
            repo_url=repo_map.repo_url,
            repo_full_name=repo_map.repo_full_name,
            default_branch=repo_map.default_branch,
            repo_sha=repo_map.repo_sha,
            files=selected_files,
            truncated=False,
        )
        result = self._call_structured(
            model=settings.gemini_fast_model,
            prompt=build_docs_prompt(smart_snapshot, scope),
            schema=DocsAnalysis,
        )
        return self._store_cached_structured(cache_key, result)

    def transcribe_audio(
        self,
        *,
        audio_bytes: bytes,
        mime_type: str,
        context: str = "",
    ) -> str:
        client = self._get_client()
        file_obj = io.BytesIO(audio_bytes)
        suffix = ".webm"
        if "wav" in mime_type:
            suffix = ".wav"
        elif "mpeg" in mime_type or "mp3" in mime_type:
            suffix = ".mp3"
        elif "ogg" in mime_type:
            suffix = ".ogg"
        elif "mp4" in mime_type or "m4a" in mime_type:
            suffix = ".m4a"
        file_obj.name = f"bridgeai-audio{suffix}"

        uploaded = client.files.upload(
            file=file_obj,
            config=types.UploadFileConfig(
                mimeType=mime_type,
                displayName="Aline AI Core voice input",
            ),
        )
        try:
            instruction = (
                "Generate a verbatim transcript of the speech in this audio clip. "
                "Return only the spoken words as plain text. Keep product names, "
                "technical terms, numbers, currencies, percentages, Jira keys, branch "
                "names, and API names exactly when they are spoken. Do not summarize, "
                "translate, or add commentary."
            )
            if context.strip():
                instruction = f"{instruction}\n\nContext hint: {context.strip()}"
            response = client.models.generate_content(
                model=settings.gemini_audio_model,
                contents=[instruction, uploaded],
                config=types.GenerateContentConfig(
                    temperature=0.0,
                ),
            )
            text = (getattr(response, "text", None) or "").strip()
            if not text:
                raise RuntimeError("Gemini returned an empty transcript.")
            return text.strip().strip("\"'")
        finally:
            try:
                if getattr(uploaded, "name", None):
                    client.files.delete(name=uploaded.name)
            except Exception:
                pass

    def explain_diff(self, repo_full_name: str, diff: str, event_type: str, title: str) -> DiffAnalysis:
        return self._call_structured(
            model=settings.gemini_fast_model,
            prompt=build_diff_prompt(repo_full_name, diff, event_type, title),
            schema=DiffAnalysis,
        )

    def plan_requirement(
        self,
        snapshot: RepoSnapshot,
        requirement: str,
        github_service,
    ) -> RequirementPlan:
        def get_repo_tree() -> list[str]:
            """Return the list of relevant source files in the repository."""

            return github_service.get_repo_tree(snapshot.repo_url)

        def get_file_contents(paths: list[str]) -> dict[str, str]:
            """Return the latest content for a list of repository file paths."""

            files = github_service.get_file_contents(snapshot.repo_url, paths)
            return {file.path: file.content for file in files}

        research_notes = self._call_text(
            model=settings.gemini_reasoning_model,
            prompt=build_requirement_research_prompt(snapshot.repo_url, requirement),
            tools=[get_repo_tree, get_file_contents],
        )
        return self._call_structured(
            model=settings.gemini_reasoning_model,
            prompt=build_requirement_plan_prompt(snapshot, requirement, research_notes),
            schema=RequirementPlan,
        )

    def generate_patch_set(
        self,
        snapshot: RepoSnapshot,
        requirement: str,
        plan: RequirementPlan,
        files: list[RepoFile],
    ) -> RequirementPatchSet:
        patch_set = self._call_structured(
            model=settings.gemini_reasoning_model,
            prompt=build_patch_prompt(snapshot, requirement, plan, files),
            schema=RequirementPatchSet,
        )
        if not patch_set.files:
            raise RuntimeError("Gemini returned an empty patch set.")
        return patch_set

    def classify_intent(
        self,
        *,
        user_request: str,
        repo_url: str | None,
        active_flow: str | None,
    ) -> IntentClassification:
        return self._call_structured(
            model=settings.gemini_fast_model,
            prompt=build_intent_classification_prompt(
                user_request=user_request,
                repo_url=repo_url,
                active_flow=active_flow,
            ),
            schema=IntentClassification,
        )

    def analyze_task_creator_context(
        self,
        *,
        user_request: str,
        repo_map: RepoMap | None,
        selected_files: list[RepoFile],
    ) -> TaskCreatorContextResult:
        if repo_map is not None:
            cache_key = (
                f"task-creator-context:{settings.gemini_reasoning_model}:"
                f"{repo_map.repo_full_name}:{repo_map.repo_sha}:"
                f"{self._paths_signature(selected_files)}:{_hash_cache_text(user_request.strip())}"
            )
        else:
            cache_key = (
                f"task-creator-context:no-repo:{settings.gemini_reasoning_model}:"
                f"{_hash_cache_text(user_request.strip())}"
            )
        cached = self._get_cached_structured(cache_key)
        if cached is not None:
            return cached
        prompt = (
            build_task_creator_context_prompt(
                user_request=user_request,
                repo_full_name=repo_map.repo_full_name,
                repo_sha=repo_map.repo_sha,
                repo_context=format_repo_context(selected_files),
            )
            if repo_map is not None
            else build_task_creator_no_repo_prompt(user_request)
        )
        result = self._call_structured(
            model=settings.gemini_reasoning_model,
            prompt=prompt,
            schema=TaskCreatorContextResult,
        )
        return self._store_cached_structured(cache_key, result)

    def continue_task_creator(
        self,
        *,
        feature_request: str,
        user_message: str,
        current_state: TaskCreatorState,
    ) -> TaskCreatorTurnResult:
        return self._call_structured(
            model=settings.gemini_reasoning_model,
            prompt=build_task_creator_turn_prompt(
                feature_request=feature_request,
                user_message=user_message,
                current_state=current_state,
            ),
            schema=TaskCreatorTurnResult,
        )

    def build_jira_ticket_drafts(self, state: TaskCreatorState) -> JiraTicketDraftBundle:
        return self._call_structured(
            model=settings.gemini_reasoning_model,
            prompt=build_jira_ticket_draft_prompt(state),
            schema=JiraTicketDraftBundle,
        )


gemini_service = GeminiService()
