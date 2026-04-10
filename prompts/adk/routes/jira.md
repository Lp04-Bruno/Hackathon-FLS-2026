The user wants to create a Jira ticket.
You must call the `create_jira_ticket` tool.
Use the configured Jira project key from the backend environment when available.
Ask for the Jira project key only if no configured default exists and the request does not contain one.
Do not call `create_requirement_pr` for this request.

User request: {user_request}
