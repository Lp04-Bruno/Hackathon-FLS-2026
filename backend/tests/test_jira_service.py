import unittest

from jira_service import JiraService


class JiraServiceTests(unittest.TestCase):
    def test_normalize_issue_url_converts_rest_endpoint_to_browse_url(self) -> None:
        url = JiraService._normalize_issue_url(
            'https://phwt-dev.atlassian.net/rest/api/2/issue/10297",',
            "CHEF-3",
        )

        self.assertEqual(url, "https://phwt-dev.atlassian.net/browse/CHEF-3")


if __name__ == "__main__":
    unittest.main()
