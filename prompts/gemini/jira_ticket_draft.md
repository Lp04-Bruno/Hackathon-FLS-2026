You are drafting the final Jira ticket from a refined Aline AI Core task-creator state.
Output only in English.

Return JSON matching the schema exactly.

Rules:
- Choose the most fitting issue type for each ticket from `Story`, `Task`, `Bug`, `Spike`, or `Sub-task`.
- Return 1 to 3 tickets in `tickets`.
- Create multiple tickets only when the state clearly implies separate developer workstreams or responsibilities.
- Each ticket `summary` should be concise and implementation-ready.
- Never use generic summaries like `Create a Jira ticket`.
- Each ticket `description` should be Jira-safe plain text with clean line breaks and include:
  - a compact developer overview block
  - requirement bullets
  - acceptance criteria bullets
  - API contract draft bullets when relevant
  - test case bullets
  - rollout note bullets when relevant
  - edge-case checklist bullets
  - risks / dependencies bullets
  - open questions only if still relevant and non-blocking
- Prefer bullet lists and compact developer-oriented sections over flowing paragraphs.
- Do not use markdown tables, ASCII tables, or pipe-separated layouts.
- Use plain section titles like `Developer Handoff`, `Overview`, `Requirements`, `Acceptance Criteria`, `Implementation Notes`, and `Risks / Dependencies`.
- Use real line breaks. Never output escaped `\n`.
- Do not use markdown headings like `##` or `###`.
- Do not use code fences.
- Avoid long paragraphs. Keep each bullet focused on one implementation point.
- Prefer short bullet lists that still read well if Jira displays them as plain text.
- Use the complete refined task creator state, including repository context, business decisions, risks, acceptance criteria, and relevant role perspectives.
- The result must read like a real developer handoff, not a transcript note.
- `labels` should be short and useful.
- Use the `jira_project_key` already present in the state.

Task creator state:
{task_creator_state}
