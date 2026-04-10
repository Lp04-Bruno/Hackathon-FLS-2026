import unittest
from unittest.mock import patch

from gemini_service import gemini_service
from models import (
    FileSelection,
    RepoFile,
    RepoFilePreview,
    RepoMap,
    TaskCreatorContextResult,
    TaskCreatorState,
)


class GeminiServiceCacheTests(unittest.TestCase):
    def setUp(self) -> None:
        gemini_service.clear_caches()
        self.repo_map = RepoMap(
            repo_url="https://github.com/example/repo",
            repo_full_name="example/repo",
            default_branch="main",
            selected_branch="main",
            repo_sha="abc123",
            files=[
                RepoFilePreview(path="README.md", size=100),
                RepoFilePreview(path="calculator.py", size=320),
            ],
            total_files=2,
        )
        self.selected_files = [
            RepoFile(path="README.md", content="Loan calculator"),
            RepoFile(path="calculator.py", content="def calculate_payment(): pass"),
        ]

    def tearDown(self) -> None:
        gemini_service.clear_caches()

    @patch.object(gemini_service, "_call_structured")
    def test_select_relevant_files_uses_cache_for_same_repo_sha_and_task(self, mock_call_structured) -> None:
        mock_call_structured.return_value = FileSelection(
            paths=["calculator.py"],
            reasoning="Relevant implementation file.",
        )

        first = gemini_service.select_relevant_files(self.repo_map, "Explain the calculator")
        second = gemini_service.select_relevant_files(self.repo_map, "Explain the calculator")

        self.assertEqual(first.paths, ["calculator.py"])
        self.assertEqual(second.paths, ["calculator.py"])
        self.assertEqual(mock_call_structured.call_count, 1)

    @patch.object(gemini_service, "_call_structured")
    def test_analyze_task_creator_context_uses_cache_for_same_repo_sha_and_request(self, mock_call_structured) -> None:
        mock_call_structured.return_value = TaskCreatorContextResult(
            assistant_reply="I reviewed the repo and have one important refinement question.",
            task_creator_state=TaskCreatorState(
                active=True,
                feature_request="Add amortization schedule",
                refined_goal="Add amortization schedule support",
            ),
        )

        first = gemini_service.analyze_task_creator_context(
            user_request="Add amortization schedule",
            repo_map=self.repo_map,
            selected_files=self.selected_files,
        )
        second = gemini_service.analyze_task_creator_context(
            user_request="Add amortization schedule",
            repo_map=self.repo_map,
            selected_files=self.selected_files,
        )

        self.assertEqual(first.assistant_reply, second.assistant_reply)
        self.assertEqual(first.task_creator_state.refined_goal, second.task_creator_state.refined_goal)
        self.assertEqual(mock_call_structured.call_count, 1)


if __name__ == "__main__":
    unittest.main()
