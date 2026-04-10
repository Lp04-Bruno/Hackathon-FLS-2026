import type { ChatMessage, TaskCreatorState } from "../types";

export function getErrorMessage(error: unknown) {
  if (typeof error === "object" && error !== null && "response" in error) {
    const e = error as { response?: { data?: { detail?: string } }; message?: string };
    return e.response?.data?.detail || e.message || "Unknown error";
  }
  return error instanceof Error ? error.message : "Unknown error";
}

export function buildLoadingMessages(messages: ChatMessage[], taskCreatorData: TaskCreatorState | null) {
  const lastUserMessage = [...messages].reverse().find((msg) => msg.role === "user")?.content.toLowerCase() || "";

  if (taskCreatorData?.active) {
    if (taskCreatorData.action_decision_required) {
      return [
        "Aline is preparing the final delivery options.",
        "Aline is checking whether this is ready for Jira or implementation.",
      ];
    }
    return [
      "Aline is refining the request with the connected repository in mind.",
      "Aline is shaping a developer-ready handoff from your answers.",
      "Aline is checking business and implementation details for the next step.",
    ];
  }

  if (lastUserMessage.includes("doc") || lastUserMessage.includes("readme")) {
    return [
      "Aline is drafting clean documentation from the repository context.",
      "Aline is shaping the output into a structured handoff document.",
    ];
  }

  if (lastUserMessage.includes("diagram") || lastUserMessage.includes("explain") || lastUserMessage.includes("function")) {
    return [
      "Aline is tracing the relevant code flow.",
      "Aline is translating the implementation into a business-friendly explanation.",
      "Aline is mapping the workflow for a clearer visual overview.",
    ];
  }

  if (lastUserMessage.includes("change") || lastUserMessage.includes("recent")) {
    return [
      "Aline is reviewing the latest repository activity.",
      "Aline is turning technical changes into a clearer update.",
    ];
  }

  if (lastUserMessage.includes("jira")) {
    return [
      "Aline is preparing the Jira-ready handoff.",
      "Aline is checking the ticket context before delivery.",
    ];
  }

  if (lastUserMessage.includes("pr") || lastUserMessage.includes("implement")) {
    return [
      "Aline is reviewing the repository for the implementation path.",
      "Aline is preparing the next delivery step from the connected codebase.",
    ];
  }

  return [
    "Aline is reading the connected repository and your request.",
    "Aline is shaping a clear answer from the current code context.",
    "Aline is checking the best next step for this conversation.",
  ];
}
