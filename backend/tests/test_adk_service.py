import asyncio
import unittest
from datetime import datetime, timezone
from unittest.mock import AsyncMock, patch

from chat_orchestrator import BridgeAdkService
from models import (
    IntentClassification,
    JiraIssueCreateResponse,
    JiraTicketDraftBundle,
    QuestionAnalysis,
    RepoFile,
    RepoMap,
    RepoWorkspace,
    TaskCreatorContextResult,
    TaskCreatorReadiness,
    TaskCreatorState,
    TaskCreatorTurnResult,
    TimelineEvent,
)


class BridgeAdkToolTests(unittest.TestCase):
    def setUp(self) -> None:
        self.service = BridgeAdkService()
        self.repo_url = "https://github.com/skleinke/ChefTreffHackFIChallenge_v2"
        self.repo_map = RepoMap(
            repo_url=self.repo_url,
            repo_full_name="skleinke/ChefTreffHackFIChallenge_v2",
            default_branch="main",
            repo_sha="503622062f6cab824397d7aa01bb04f8127ee1c6",
            files=[
                {"path": "README.md", "size": 120, "preview": ""},
                {"path": "calculator.py", "size": 280, "preview": ""},
            ],
            total_files=2,
        )
        self.repo_files = [
            RepoFile(path="README.md", content="Loan calculator"),
            RepoFile(path="calculator.py", content="def calculate_payment(): pass"),
        ]

    @patch("chat_orchestrator.github_service.get_repo_workspace")
    def test_connect_repository_updates_state(self, mock_workspace) -> None:
        mock_workspace.return_value = RepoWorkspace(
            repo_url=self.repo_url,
            repo_full_name="skleinke/ChefTreffHackFIChallenge_v2",
            default_branch="main",
            last_seen_sha=self.repo_map.repo_sha,
            connected_at=datetime.now(timezone.utc),
        )

        result = self.service.connect_repository(self.repo_url)

        self.assertEqual(result["status"], "ok")
        self.assertEqual(self.service._state["intent"], "repo_connect")
        self.assertEqual(self.service._state["repo_url"], self.repo_url)

    @patch("chat_orchestrator.gemini_service.answer_question_smart")
    @patch("chat_orchestrator.github_service.get_file_contents")
    @patch("chat_orchestrator.github_service.get_repo_map")
    def test_answer_question_records_repo_context(
        self,
        mock_repo_map,
        mock_get_files,
        mock_answer,
    ) -> None:
        mock_repo_map.return_value = self.repo_map
        mock_get_files.return_value = self.repo_files
        mock_answer.return_value = QuestionAnalysis(
            answer="It calculates monthly loan payments.",
            citations=["README.md", "calculator.py"],
            mermaid_diagram="flowchart TD\nA[Customer enters values] --> B[System calculates payment]",
            diagram_title="Payment flow",
        )
        self.service._state["repo_url"] = self.repo_url

        result = self.service.answer_codebase_question("Explain the calculator")

        self.assertEqual(result["status"], "ok")
        self.assertEqual(self.service._state["intent"], "repo_question")
        self.assertEqual(self.service._state["last_files_read"], ["README.md", "calculator.py"])
        self.assertIn("```mermaid", self.service._state["last_reply"])

    @patch("chat_orchestrator.list_events")
    def test_show_recent_changes_serializes_events(self, mock_list_events) -> None:
        mock_list_events.return_value = [
            TimelineEvent(
                repo_full_name="skleinke/ChefTreffHackFIChallenge_v2",
                event_type="push",
                title="Push to main",
                business_summary="Added a new calculator behavior.",
                sha_or_pr="abc123",
                created_at=datetime.now(timezone.utc),
            )
        ]
        self.service._state["repo_url"] = self.repo_url

        result = self.service.show_recent_changes()

        self.assertEqual(result["status"], "ok")
        self.assertEqual(self.service._state["intent"], "recent_changes")
        self.assertEqual(len(self.service._state["last_events"]), 1)

    @patch("chat_orchestrator.gemini_service.analyze_task_creator_context")
    @patch("chat_orchestrator.github_service.get_file_contents")
    @patch("chat_orchestrator.github_service.get_repo_map")
    def test_chat_routes_feature_request_to_task_creator(
        self,
        mock_repo_map,
        mock_get_files,
        mock_context,
    ) -> None:
        self.service._state["repo_url"] = self.repo_url
        mock_repo_map.return_value = self.repo_map
        mock_get_files.return_value = self.repo_files
        mock_context.return_value = TaskCreatorContextResult(
            assistant_reply="I reviewed the repo and have two questions before I create the Jira task.",
            task_creator_state=TaskCreatorState(
                active=True,
                phase="refinement",
                feature_request="Create feature xyz",
                refined_goal="Add feature xyz to the calculator flow",
                conversation_summary="Feature touches the calculator logic and user-facing flow.",
                repo_context_available=True,
                requirements=["Add the feature"],
                questions_pending=[
                    {
                        "id": "scope",
                        "question": "Should this apply to all calculator entry points?",
                        "why_it_matters": "The repo has multiple calculation paths.",
                        "perspective": "Operations",
                    }
                ],
                questions_asked_count=1,
                readiness=TaskCreatorReadiness(score=0.4, ready_for_ticket=False),
            ),
        )

        response = asyncio.run(self.service.chat(message="Create feature xyz", repo_url=self.repo_url))

        self.assertEqual(response.intent, "task_creator")
        self.assertEqual(response.active_flow, "task_creator")
        self.assertIsNotNone(response.task_creator)
        self.assertEqual(response.task_creator.phase, "refinement")
        self.assertIn("One quick question", response.reply)
        self.assertIn("Should this apply to all calculator entry points?", response.reply)

    @patch("chat_orchestrator.gemini_service.continue_task_creator")
    def test_task_creator_followup_asks_for_delivery_choice(
        self,
        mock_continue,
    ) -> None:
        self.service._state["active_flow"] = "task_creator"
        self.service._state["task_creator_state"] = TaskCreatorState(
            active=True,
            phase="refinement",
            feature_request="Create feature xyz",
            refined_goal="Add feature xyz",
            conversation_summary="Ready except for final confirmation.",
            questions_asked_count=1,
            readiness=TaskCreatorReadiness(score=0.7, ready_for_ticket=False),
        ).model_dump(mode="json")

        mock_continue.return_value = TaskCreatorTurnResult(
            assistant_reply="Perfect, we have enough detail.",
            task_creator_state=TaskCreatorState(
                active=True,
                phase="ready_for_ticket",
                feature_request="Create feature xyz",
                refined_goal="Add feature xyz",
                conversation_summary="Ready for Jira.",
                requirements=["Ship feature xyz"],
                acceptance_criteria=["Feature xyz appears in the calculator flow"],
                questions_asked_count=1,
                readiness=TaskCreatorReadiness(score=0.95, ready_for_ticket=True),
                jira_project_key="PROJ",
                action_options=[],
            ),
        )

        response = asyncio.run(self.service.chat(message="Apply it to all calculator paths.", repo_url=self.repo_url))

        self.assertEqual(response.intent, "task_creator")
        self.assertEqual(response.active_flow, "task_creator")
        self.assertTrue(response.task_creator.action_decision_required)
        self.assertEqual(response.task_creator.action_options, ["Create Jira ticket(s)", "Implement and open PR"])
        self.assertIn("Please choose one final delivery option", response.reply)
        self.assertIn("1. Create Jira ticket(s)", response.reply)
        self.assertIn("2. Implement and open PR", response.reply)

    @patch("chat_orchestrator.jira_service.create_issue", new_callable=AsyncMock)
    @patch("chat_orchestrator.gemini_service.build_jira_ticket_drafts")
    def test_task_creator_delivery_choice_creates_jira_ticket(
        self,
        mock_draft,
        mock_create_issue,
    ) -> None:
        self.service._state["active_flow"] = "task_creator"
        self.service._state["task_creator_state"] = TaskCreatorState(
            active=True,
            phase="ready_for_delivery",
            feature_request="Create feature xyz",
            refined_goal="Add feature xyz",
            conversation_summary="Ready for delivery choice.",
            readiness=TaskCreatorReadiness(score=0.95, ready_for_ticket=True),
            jira_project_key="PROJ",
            api_contract_draft=["POST /features accepts the requested payload and validates required fields."],
            test_cases=["Create the feature successfully with valid input."],
            rollout_notes=["Release behind the existing feature toggle if available."],
            edge_case_checklist=["Reject malformed requests with a clear validation error."],
            action_decision_required=True,
        ).model_dump(mode="json")

        mock_draft.return_value = JiraTicketDraftBundle(
            tickets=[
                {
                    "project_key": "PROJ",
                    "summary": "Implement feature xyz",
                    "description": "Refined Jira description",
                    "labels": ["feature-xyz"],
                }
            ]
        )
        mock_create_issue.return_value = JiraIssueCreateResponse(
            status="ok",
            message="Created Jira issue PROJ-123.",
            issue_key="PROJ-123",
            issue_url="https://example.atlassian.net/browse/PROJ-123",
        )

        response = asyncio.run(self.service.chat(message="Create Jira ticket(s)", repo_url=self.repo_url))

        self.assertEqual(response.intent, "task_creator")
        self.assertIsNotNone(response.final_artifact)
        self.assertEqual(response.final_artifact.issue_key, "PROJ-123")
        self.assertEqual(response.active_flow, None)
        request = mock_create_issue.await_args.args[0]
        self.assertEqual(request.summary, "Implement feature xyz")
        self.assertIn("Developer Handoff", request.description)
        self.assertIn("Overview", request.description)
        self.assertIn("Requirements", request.description)
        self.assertIn("Acceptance Criteria", request.description)
        self.assertIn("API Contract Draft", request.description)
        self.assertIn("Developer Test Cases", request.description)
        self.assertIn("Rollout Notes", request.description)
        self.assertIn("Edge-case Checklist", request.description)
        self.assertIn("Ready for delivery choice.", request.description)
        self.assertNotIn("Field | Value", request.description)
        self.assertEqual(request.issue_type, "Story")

    @patch("chat_orchestrator._configured_jira_project_key", return_value="CHEF")
    @patch("chat_orchestrator.jira_service.create_issue", new_callable=AsyncMock)
    @patch("chat_orchestrator.gemini_service.build_jira_ticket_drafts")
    def test_task_creator_uses_configured_jira_key_without_asking(
        self,
        mock_draft,
        mock_create_issue,
        _mock_default_key,
    ) -> None:
        self.service._state["active_flow"] = "task_creator"
        self.service._state["task_creator_state"] = TaskCreatorState(
            active=True,
            phase="ready_for_delivery",
            feature_request="Create feature xyz",
            refined_goal="Add feature xyz",
            conversation_summary="Ready for delivery choice.",
            readiness=TaskCreatorReadiness(score=0.95, ready_for_ticket=True),
            action_decision_required=True,
        ).model_dump(mode="json")

        mock_draft.return_value = JiraTicketDraftBundle(
            tickets=[
                {
                    "project_key": "CHEF",
                    "summary": "Implement feature xyz",
                    "description": "Refined Jira description",
                    "labels": ["feature-xyz"],
                }
            ]
        )
        mock_create_issue.return_value = JiraIssueCreateResponse(
            status="ok",
            message="Created Jira issue CHEF-123.",
            issue_key="CHEF-123",
            issue_url="https://example.atlassian.net/browse/CHEF-123",
        )

        response = asyncio.run(self.service.chat(message="Create Jira ticket(s)", repo_url=self.repo_url))

        self.assertEqual(response.intent, "task_creator")
        self.assertEqual(response.final_artifact.issue_key, "CHEF-123")
        self.assertNotIn("project key", response.reply.lower())

    @patch("chat_orchestrator.jira_service.create_issue", new_callable=AsyncMock)
    @patch("chat_orchestrator.gemini_service.build_jira_ticket_drafts")
    @patch("chat_orchestrator.gemini_service.classify_intent")
    def test_task_creator_final_jira_choice_keeps_refined_context_even_if_router_detects_jira(
        self,
        mock_classify,
        mock_draft,
        mock_create_issue,
    ) -> None:
        self.service._state["active_flow"] = "task_creator"
        self.service._state["task_creator_state"] = TaskCreatorState(
            active=True,
            phase="ready_for_delivery",
            feature_request="Fix monthly loan term calculation bug",
            refined_goal="Fix monthly loan term calculation for single requests only",
            conversation_summary="The API should support single requests only and must handle impossible repayment scenarios.",
            requirements=[
                "Support loan term calculation.",
                "Restrict the endpoint to single-request processing.",
            ],
            acceptance_criteria=[
                "Return a clear result for valid inputs.",
                "Return a business-friendly response when the payment cannot cover accruing interest.",
            ],
            risks=["High-volume calculations are out of scope for this release."],
            jira_project_key="CHEF",
            action_decision_required=True,
        ).model_dump(mode="json")

        mock_classify.return_value = IntentClassification(
            intent="jira_ticket",
            confidence=0.98,
            task_summary="create a jira ticket",
        )
        mock_draft.return_value = JiraTicketDraftBundle(
            tickets=[
                {
                    "project_key": "CHEF",
                    "summary": "Create a Jira ticket",
                    "description": "Requested via chat:\n\ncreate a jira ticket",
                    "labels": ["loan"],
                }
            ]
        )
        mock_create_issue.return_value = JiraIssueCreateResponse(
            status="ok",
            message="Created Jira issue CHEF-77.",
            issue_key="CHEF-77",
            issue_url="https://example.atlassian.net/browse/CHEF-77",
        )

        response = asyncio.run(self.service.chat(message="create a jira ticket", repo_url=self.repo_url))

        self.assertEqual(response.final_artifact.issue_key, "CHEF-77")
        request = mock_create_issue.await_args.args[0]
        self.assertEqual(request.summary, "Fix monthly loan term calculation for single requests only")
        self.assertIn("Developer Handoff", request.description)
        self.assertIn("Overview", request.description)
        self.assertIn("single requests only", request.description)
        self.assertIn("cannot cover accruing interest", request.description)
        self.assertNotIn("Requested via chat", request.description)
        self.assertNotIn("Field | Value", request.description)
        self.assertEqual(request.issue_type, "Bug")

    @patch("chat_orchestrator.jira_service.create_issue", new_callable=AsyncMock)
    @patch("chat_orchestrator.gemini_service.classify_intent")
    def test_explicit_jira_request_skips_task_creator(self, mock_classify, mock_create_issue) -> None:
        mock_classify.return_value = IntentClassification(
            intent="jira_ticket",
            confidence=0.95,
            task_summary="Create a Jira ticket for the login bug",
            jira_project_key="PROJ",
        )
        mock_create_issue.return_value = JiraIssueCreateResponse(
            status="ok",
            message="Created Jira issue PROJ-222.",
            issue_key="PROJ-222",
            issue_url="https://example.atlassian.net/browse/PROJ-222",
        )

        response = asyncio.run(self.service.chat(message="Create a Jira ticket in PROJ for the login bug", repo_url=None))

        self.assertEqual(response.intent, "jira_ticket")
        self.assertIsNone(response.task_creator)
        self.assertEqual(response.final_artifact.issue_key, "PROJ-222")


if __name__ == "__main__":
    unittest.main()
