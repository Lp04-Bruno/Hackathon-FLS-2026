export interface RepoWorkspace {
  repo_url: string;
  repo_full_name: string;
  default_branch: string;
  selected_branch: string | null;
  last_seen_sha: string;
  connected_at: string;
  latest_event_at: string | null;
  latest_event_title: string | null;
}

export interface RepoConnectResponse {
  workspace: RepoWorkspace;
  seeded_prompts: string[];
  branches: string[];
}

export interface QuestionResponse {
  answer: string;
  citations: string[];
  repo_sha: string;
  mermaid_diagram?: string;
  diagram_title?: string;
}

export interface RequirementResponse {
  summary: string;
  files_to_change: string[];
  test_plan: string[];
  pr_url: string | null;
  repo_sha: string;
  confidence: number;
  branch_name: string | null;
}

export interface JiraIssueCreateResponse {
  status: string;
  message: string;
  issue_key: string | null;
  issue_url: string | null;
}

export interface DocsResponse {
  markdown: string;
  citations: string[];
  repo_sha: string;
}

export interface TimelineEvent {
  repo_full_name: string;
  event_type: string;
  title: string;
  business_summary: string;
  sha_or_pr: string;
  created_at: string;
}

export interface EventsResponse {
  events: TimelineEvent[];
}

export interface HealthResponse {
  status: string;
  gemini_configured: boolean;
  github_write_enabled: boolean;
  jira_mcp_configured: boolean;
  target_demo_repo: string;
}

export interface RepoInsight {
  title: string;
  summary: string;
  relevant_files: string[];
}

export interface RolePerspective {
  role: string;
  reason: string;
  focus_areas: string[];
}

export interface TaskCreatorQuestion {
  id: string;
  question: string;
  why_it_matters: string;
  perspective: string;
  suggested_answers: string[];
  custom_placeholder: string;
}

export interface TaskCreatorReadiness {
  score: number;
  ready_for_ticket: boolean;
  missing_information: string[];
  blockers: string[];
}

export interface FlowArtifact {
  artifact_type: string;
  status: string;
  title: string;
  summary: string;
  project_key: string | null;
  issue_key: string | null;
  issue_url: string | null;
  pr_url?: string | null;
  branch_name?: string | null;
}

export interface TicketCandidate {
  title: string;
  summary: string;
  owner_hint: string;
  issue_type: string;
  labels: string[];
}

export interface TaskCreatorState {
  active: boolean;
  phase: string;
  feature_request: string;
  refined_goal: string;
  conversation_summary: string;
  repo_context_available: boolean;
  repo_insights: RepoInsight[];
  role_perspectives: RolePerspective[];
  requirements: string[];
  acceptance_criteria: string[];
  api_contract_draft: string[];
  test_cases: string[];
  rollout_notes: string[];
  edge_case_checklist: string[];
  risks: string[];
  dependencies: string[];
  open_questions: string[];
  questions_pending: TaskCreatorQuestion[];
  questions_asked_count: number;
  max_questions: number;
  readiness: TaskCreatorReadiness;
  jira_project_key: string | null;
  ticket_candidates: TicketCandidate[];
  action_decision_required: boolean;
  action_options: string[];
  selected_action: string;
  final_artifact: FlowArtifact | null;
  final_artifacts: FlowArtifact[];
}

export interface ClarificationOption {
  question: string;
  options: string[];
  id: string;
}

export interface FollowUpData {
  clarifications: ClarificationOption[];
  original_message: string;
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  citations?: string[];
  repoSha?: string;
  intent?: string;
  prUrl?: string | null;
  branchName?: string | null;
  events?: TimelineEvent[] | null;
  confidence?: number | null;
  filesRead?: string[] | null;
  totalFilesInRepo?: number | null;
  followup?: FollowUpData;
  followupSubmitted?: boolean;
  followupAnswers?: Record<string, string>;
  activeFlow?: string | null;
  detectedIntent?: string | null;
  taskCreator?: TaskCreatorState;
  finalArtifact?: FlowArtifact | null;
  finalArtifacts?: FlowArtifact[] | null;
}

export interface ChatRequest {
  repo_url: string | null;
  branch?: string | null;
  message: string;
  is_followup?: boolean;
}

export interface ChatResponse {
  reply: string;
  intent: string;
  detected_intent: string | null;
  active_flow: string | null;
  citations: string[];
  repo_sha: string | null;
  pr_url: string | null;
  branch_name: string | null;
  events: TimelineEvent[] | null;
  confidence: number | null;
  files_read: string[] | null;
  total_files_in_repo: number | null;
  followup: FollowUpData | null;
  task_creator: TaskCreatorState | null;
  final_artifact: FlowArtifact | null;
  final_artifacts: FlowArtifact[] | null;
}
