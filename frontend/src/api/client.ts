import axios from "axios";

import type {
  ChatResponse,
  DocsResponse,
  EventsResponse,
  HealthResponse,
  JiraIssueCreateResponse,
  QuestionResponse,
  RepoConnectResponse,
  RequirementResponse,
} from "../types";

const BASE_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";

const api = axios.create({
  baseURL: BASE_URL,
  timeout: 120_000,
  headers: {
    "Content-Type": "application/json",
  },
});

export async function fetchHealth(): Promise<HealthResponse> {
  const response = await api.get<HealthResponse>("/api/health");
  return response.data;
}

export async function connectRepoWithBranch(
  repoUrl: string,
  branch: string | null,
): Promise<RepoConnectResponse> {
  const response = await api.post<RepoConnectResponse>("/api/repos/connect", {
    repo_url: repoUrl,
    branch,
  });
  return response.data;
}

export async function askQuestion(
  repoUrl: string,
  question: string,
  branch?: string | null,
): Promise<QuestionResponse> {
  const response = await api.post<QuestionResponse>("/api/questions", {
    repo_url: repoUrl,
    question,
    branch,
  });
  return response.data;
}

export async function submitRequirement(
  repoUrl: string,
  requirement: string,
  branch?: string | null,
): Promise<RequirementResponse> {
  const response = await api.post<RequirementResponse>("/api/requirements", {
    repo_url: repoUrl,
    requirement,
    branch,
  });
  return response.data;
}

export async function generateDocs(
  repoUrl: string,
  scope: string,
  branch?: string | null,
): Promise<DocsResponse> {
  const response = await api.post<DocsResponse>("/api/docs", {
    repo_url: repoUrl,
    scope,
    branch,
  });
  return response.data;
}

export async function fetchEvents(repoUrl: string): Promise<EventsResponse> {
  const response = await api.get<EventsResponse>("/api/events", {
    params: { repo_url: repoUrl },
  });
  return response.data;
}

export async function createJiraIssue(payload: {
  project_key: string;
  summary: string;
  issue_type?: string;
  description?: string;
  assignee?: string | null;
  components?: string[];
  labels?: string[];
  parent?: string | null;
  epic_key?: string | null;
  additional_fields?: Record<string, unknown>;
}): Promise<JiraIssueCreateResponse> {
  const response = await api.post<JiraIssueCreateResponse>("/api/jira/issues", payload);
  return response.data;
}

export async function sendChatMessage(
  message: string,
  repoUrl: string | null,
  branch: string | null = null,
  isFollowup: boolean = false,
): Promise<ChatResponse> {
  const response = await api.post<ChatResponse>("/api/chat", {
    repo_url: repoUrl,
    branch,
    message,
    is_followup: isFollowup,
  });
  return response.data;
}

export async function transcribeAudio(audioBlob: Blob): Promise<string> {
  const formData = new FormData();
  formData.append("audio", audioBlob, "recording.webm");
  const response = await axios.post<{ text: string }>(
    `${BASE_URL}/api/transcribe`,
    formData,
    { headers: { "Content-Type": "multipart/form-data" }, timeout: 30_000 },
  );
  return response.data.text;
}
