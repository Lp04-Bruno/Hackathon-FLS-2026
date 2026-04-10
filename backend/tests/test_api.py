import json
import unittest
from base64 import b64encode
from datetime import datetime, timezone
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from main import app
from models import (
    ChatResponse,
    DiffAnalysis,
    DocsAnalysis,
    FilePatch,
    JiraIssueCreateResponse,
    QuestionAnalysis,
    RepoFile,
    RepoSnapshot,
    RepoWorkspace,
    RequirementPatchSet,
    RequirementPlan,
    TimelineEvent,
)
from store import EVENTS_BY_REPO, SEEN_DELIVERY_IDS, WORKSPACES


def _sample_snapshot() -> RepoSnapshot:
    return RepoSnapshot(
        repo_url="https://github.com/skleinke/ChefTreffHackFIChallenge_v2",
        repo_full_name="skleinke/ChefTreffHackFIChallenge_v2",
        default_branch="main",
        selected_branch="main",
        repo_sha="503622062f6cab824397d7aa01bb04f8127ee1c6",
        files=[
            RepoFile(path="README.md", content="Loan calculator"),
            RepoFile(path="calculator.py", content="def calculate_payment(): pass"),
            RepoFile(path="test_calculator.py", content="def test_payment(): pass"),
        ],
    )


class ApiRouteTests(unittest.TestCase):
    def setUp(self) -> None:
        WORKSPACES.clear()
        EVENTS_BY_REPO.clear()
        SEEN_DELIVERY_IDS.clear()
        self.client = TestClient(app)
        self.snapshot = _sample_snapshot()

    @patch("routes.github_service.can_submit_changes")
    def test_health_endpoint(self, mock_can_submit_changes) -> None:
        mock_can_submit_changes.return_value = True
        response = self.client.get("/api/health")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["status"], "ok")
        self.assertIn("gemini_configured", data)
        self.assertIn("github_write_enabled", data)
        self.assertIn("jira_mcp_configured", data)

    @patch("routes.github_service.list_branches")
    @patch("routes.repo_service.sync_workspace")
    @patch("routes.github_service.get_repo_snapshot")
    def test_connect_repo(self, mock_snapshot, mock_sync_workspace, mock_list_branches) -> None:
        mock_snapshot.return_value = self.snapshot
        mock_sync_workspace.return_value = RepoWorkspace(
            repo_url=self.snapshot.repo_url,
            repo_full_name=self.snapshot.repo_full_name,
            default_branch=self.snapshot.default_branch,
            selected_branch="feature/docs",
            last_seen_sha=self.snapshot.repo_sha,
            connected_at=datetime.now(timezone.utc),
        )
        mock_list_branches.return_value = ["feature/docs", "main", "release"]
        response = self.client.post(
            "/api/repos/connect",
            json={"repo_url": self.snapshot.repo_url, "branch": "feature/docs"},
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(
            data["workspace"]["repo_full_name"], "skleinke/ChefTreffHackFIChallenge_v2"
        )
        self.assertEqual(data["workspace"]["selected_branch"], "feature/docs")
        self.assertEqual(data["branches"], ["feature/docs", "main", "release"])
        self.assertGreaterEqual(len(data["seeded_prompts"]), 1)

    @patch("routes.gemini_service.answer_question")
    @patch("routes.github_service.get_repo_snapshot")
    def test_question_endpoint(self, mock_snapshot, mock_answer_question) -> None:
        mock_snapshot.return_value = self.snapshot
        mock_answer_question.return_value = QuestionAnalysis(
            answer="It calculates monthly loan payments.",
            citations=["README.md", "calculator.py"],
        )
        response = self.client.post(
            "/api/questions",
            json={
                "repo_url": self.snapshot.repo_url,
                "question": "What does this app do?",
            },
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn("monthly loan payments", data["answer"])
        self.assertEqual(data["citations"], ["README.md", "calculator.py"])

    @patch("routes.gemini_service.generate_docs")
    @patch("routes.github_service.get_repo_snapshot")
    def test_docs_endpoint(self, mock_snapshot, mock_generate_docs) -> None:
        mock_snapshot.return_value = self.snapshot
        mock_generate_docs.return_value = DocsAnalysis(
            markdown="# Overview\n\nLoan calculator.",
            citations=["README.md"],
        )
        response = self.client.post(
            "/api/docs",
            json={"repo_url": self.snapshot.repo_url, "scope": "overview"},
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn("# Overview", data["markdown"])
        self.assertEqual(data["citations"], ["README.md"])

    @patch("routes.gemini_service.transcribe_audio")
    def test_audio_transcription_endpoint(self, mock_transcribe_audio) -> None:
        mock_transcribe_audio.return_value = "Create the Jira ticket."
        response = self.client.post(
            "/api/audio/transcribe",
            json={
                "audio_base64": b64encode(b"fake-audio").decode("ascii"),
                "mime_type": "audio/webm",
                "context": "Task refinement answer",
            },
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["transcript"], "Create the Jira ticket.")

    @patch("routes.gemini_service.transcribe_audio")
    def test_upload_audio_transcription_endpoint(self, mock_transcribe_audio) -> None:
        mock_transcribe_audio.return_value = "Create the Jira ticket."
        response = self.client.post(
            "/api/transcribe",
            files={"audio": ("recording.webm", b"fake-audio", "audio/webm")},
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["text"], "Create the Jira ticket.")

    @patch("routes.github_service.can_submit_changes")
    @patch("routes.github_service.prepare_repo_for_changes")
    @patch("routes.pr_service.create_requirement_pull_request")
    @patch("routes.gemini_service.generate_patch_set")
    @patch("routes.gemini_service.plan_requirement")
    @patch("routes.github_service.get_file_contents")
    @patch("routes.github_service.get_repo_snapshot")
    def test_requirement_endpoint(
        self,
        mock_snapshot,
        mock_get_file_contents,
        mock_plan_requirement,
        mock_generate_patch_set,
        mock_create_requirement_pull_request,
        mock_prepare_repo_for_changes,
        mock_can_submit_changes,
    ) -> None:
        mock_can_submit_changes.return_value = True
        mock_prepare_repo_for_changes.return_value = None
        mock_snapshot.return_value = self.snapshot
        mock_get_file_contents.return_value = self.snapshot.files
        mock_plan_requirement.return_value = RequirementPlan(
            summary="Add a loan term feature.",
            files_to_change=["calculator.py", "test_calculator.py"],
            test_plan=["Add tests for loan term calculation."],
            rationale="Loan term is missing from the current calculator flow.",
        )
        mock_generate_patch_set.return_value = RequirementPatchSet(
            summary="Added a loan term calculation flow.",
            confidence=0.84,
            test_plan=["Run calculator tests."],
            files=[
                FilePatch(
                    path="calculator.py",
                    content="print('updated')",
                    change_summary="Add loan term logic.",
                )
            ],
        )
        mock_create_requirement_pull_request.return_value = {
            "summary": "Added a loan term calculation flow.",
            "files_to_change": ["calculator.py"],
            "test_plan": ["Run calculator tests."],
            "pr_url": "https://github.com/example/repo/pull/1",
            "repo_sha": self.snapshot.repo_sha,
            "confidence": 0.84,
            "branch_name": "bridgeai/loan-term-123456",
        }
        response = self.client.post(
            "/api/requirements",
            json={
                "repo_url": self.snapshot.repo_url,
                "requirement": "Add loan term calculation.",
            },
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data["pr_url"].endswith("/pull/1"))
        self.assertEqual(data["files_to_change"], ["calculator.py"])

    @patch("routes.jira_service.create_issue", new_callable=AsyncMock)
    def test_create_jira_issue_endpoint(self, mock_create_issue) -> None:
        mock_create_issue.return_value = JiraIssueCreateResponse(
            status="ok",
            message="Created Jira issue PROJ-123.",
            issue_key="PROJ-123",
            issue_url="https://example.atlassian.net/browse/PROJ-123",
        )
        response = self.client.post(
            "/api/jira/issues",
            json={
                "project_key": "PROJ",
                "summary": "Add Jira integration",
                "issue_type": "Task",
                "description": "Create tickets through MCP.",
                "labels": ["bridgeai"],
            },
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["issue_key"], "PROJ-123")
        self.assertTrue(data["issue_url"].endswith("/PROJ-123"))

    @patch("routes.webhook_service.build_event")
    def test_github_webhook_endpoint(self, mock_build_event) -> None:
        mock_build_event.return_value = TimelineEvent(
            repo_full_name="skleinke/ChefTreffHackFIChallenge_v2",
            event_type="push",
            title="Push to main",
            business_summary="A business-facing summary.",
            sha_or_pr="abc123",
            created_at=datetime.now(timezone.utc),
        )
        response = self.client.post(
            "/api/github/webhook",
            content=json.dumps(
                {
                    "repository": {
                        "html_url": self.snapshot.repo_url,
                        "full_name": self.snapshot.repo_full_name,
                    }
                }
            ),
            headers={
                "X-GitHub-Event": "push",
                "X-GitHub-Delivery": "delivery-1",
                "Content-Type": "application/json",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["created_event"])

    @patch("routes.bridge_adk_service.chat", new_callable=AsyncMock)
    def test_chat_endpoint(self, mock_chat) -> None:
        mock_chat.return_value = ChatResponse(
            reply="Connected to **skleinke/ChefTreffHackFIChallenge_v2**.",
            intent="repo_connect",
            citations=[],
            repo_sha="5036220",
            pr_url=None,
            branch_name=None,
            events=None,
            confidence=None,
        )
        response = self.client.post(
            "/api/chat",
            json={"repo_url": self.snapshot.repo_url, "message": "connect this repo"},
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["intent"], "repo_connect")
        self.assertIn("Connected to", data["reply"])


if __name__ == "__main__":
    unittest.main()
