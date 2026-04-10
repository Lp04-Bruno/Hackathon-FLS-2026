import type { ReactNode } from "react";

import type { TaskCreatorState } from "../types";

function BField({ label, value }: { label: string; value: string }) {
  return value ? (
    <div style={bs.fieldRow}>
      <span style={bs.fieldLabel}>{label}:</span>
      <span>{value}</span>
    </div>
  ) : null;
}

function humanizeTaskCreatorPhase(phase: string) {
  switch (phase) {
    case "discovery":
      return "Understanding the request";
    case "refinement":
      return "Refining the details";
    case "ready_for_ticket":
    case "ready_for_delivery":
      return "Ready for delivery";
    default:
      return phase.split("_").join(" ");
  }
}

export default function TaskCreatorPanel({ data }: { data: TaskCreatorState }) {
  const readinessPct = Math.round((data.readiness?.score ?? 0) * 100);
  const currentQuestion = data.questions_pending[0];
  const knownPoints = [
    ...data.repo_insights.slice(0, 2).map((insight) => insight.summary),
    ...data.role_perspectives.slice(0, 2).map((role) => role.reason || role.focus_areas[0] || role.role),
  ].filter(Boolean);
  const inputNeeded = [
    ...data.readiness.missing_information,
    ...data.readiness.blockers,
    ...data.open_questions,
  ].filter(Boolean);
  const nextSteps: string[] = [];

  if (currentQuestion) {
    nextSteps.push("Answer the current question in chat. Aline AI Core will keep it to one question at a time.");
  } else if (data.action_decision_required) {
    nextSteps.push("Choose the final delivery option in chat.");
  } else if (data.readiness.ready_for_ticket) {
    nextSteps.push("The request is refined enough for delivery.");
  } else {
    nextSteps.push("Aline AI Core is still refining the request before delivery.");
  }

  if (data.jira_project_key) {
    nextSteps.push(`Jira is already configured for project ${data.jira_project_key}.`);
  }
  if (data.ticket_candidates.length > 1) {
    nextSteps.push(`This may be split into ${data.ticket_candidates.length} developer tickets.`);
  }
  if (data.action_decision_required) {
    nextSteps.push("You can choose Jira ticket creation or full implementation with a new PR.");
  }

  const sections: Array<{ id: string; label: string; filled: boolean; content: ReactNode }> = [
    {
      id: "summary",
      label: "What this is about",
      filled: !!(data.feature_request || data.refined_goal || data.conversation_summary),
      content: (
        <div style={bs.sectionContent}>
          <BField label="Request" value={data.feature_request} />
          <BField label="Goal" value={data.refined_goal} />
          {data.conversation_summary ? <p style={bs.bodyText}>{data.conversation_summary}</p> : null}
        </div>
      ),
    },
    {
      id: "known",
      label: "What we already know",
      filled: knownPoints.length > 0 || data.requirements.length > 0 || data.acceptance_criteria.length > 0,
      content: (
        <div style={bs.sectionContent}>
          {knownPoints.length > 0 ? (
            <ul style={bs.bulletList}>
              {knownPoints.map((item) => <li key={item}>{item}</li>)}
            </ul>
          ) : null}
          {data.requirements.length > 0 ? (
            <>
              <p style={bs.subHeader}>Planned outcome</p>
              <ul style={bs.bulletList}>
                {data.requirements.slice(0, 4).map((item) => <li key={item}>{item}</li>)}
              </ul>
            </>
          ) : null}
          {data.acceptance_criteria.length > 0 ? (
            <>
              <p style={bs.subHeader}>Success looks like</p>
              <ul style={bs.bulletList}>
                {data.acceptance_criteria.slice(0, 4).map((item) => <li key={item}>{item}</li>)}
              </ul>
            </>
          ) : null}
        </div>
      ),
    },
    {
      id: "delivery",
      label: "Developer delivery assets",
      filled:
        data.api_contract_draft.length > 0 ||
        data.test_cases.length > 0 ||
        data.rollout_notes.length > 0 ||
        data.edge_case_checklist.length > 0 ||
        data.ticket_candidates.length > 0,
      content: (
        <div style={bs.sectionContent}>
          {data.ticket_candidates.length > 0 ? (
            <>
              <p style={bs.subHeader}>Planned tickets</p>
              <ul style={bs.bulletList}>
                {data.ticket_candidates.slice(0, 4).map((candidate) => (
                  <li key={`${candidate.title}-${candidate.issue_type}`}>
                    <strong>{candidate.issue_type}</strong>: {candidate.title}
                  </li>
                ))}
              </ul>
            </>
          ) : null}
          {data.api_contract_draft.length > 0 ? (
            <>
              <p style={bs.subHeader}>API contract draft</p>
              <ul style={bs.bulletList}>
                {data.api_contract_draft.slice(0, 4).map((item) => <li key={item}>{item}</li>)}
              </ul>
            </>
          ) : null}
          {data.test_cases.length > 0 ? (
            <>
              <p style={bs.subHeader}>Developer test cases</p>
              <ul style={bs.bulletList}>
                {data.test_cases.slice(0, 4).map((item) => <li key={item}>{item}</li>)}
              </ul>
            </>
          ) : null}
          {data.edge_case_checklist.length > 0 ? (
            <>
              <p style={bs.subHeader}>Edge-case checklist</p>
              <ul style={bs.bulletList}>
                {data.edge_case_checklist.slice(0, 4).map((item) => <li key={item}>{item}</li>)}
              </ul>
            </>
          ) : null}
          {data.rollout_notes.length > 0 ? (
            <>
              <p style={bs.subHeader}>Rollout notes</p>
              <ul style={bs.bulletList}>
                {data.rollout_notes.slice(0, 4).map((item) => <li key={item}>{item}</li>)}
              </ul>
            </>
          ) : null}
        </div>
      ),
    },
    {
      id: "needs",
      label: "What still needs your input",
      filled: !!currentQuestion || inputNeeded.length > 0,
      content: (
        <div style={bs.sectionContent}>
          {currentQuestion ? (
            <div style={bs.listBlock}>
              <strong>{currentQuestion.question}</strong>
              {currentQuestion.why_it_matters ? <p style={bs.bodyText}>{currentQuestion.why_it_matters}</p> : null}
            </div>
          ) : null}
          {inputNeeded.length > 0 ? (
            <>
              <p style={bs.subHeader}>Still unclear</p>
              <ul style={bs.bulletList}>
                {inputNeeded.slice(0, 4).map((item) => <li key={item}>{item}</li>)}
              </ul>
            </>
          ) : null}
        </div>
      ),
    },
    {
      id: "next",
      label: "What happens next",
      filled: nextSteps.length > 0 || data.final_artifacts.length > 0,
      content: (
        <div style={bs.sectionContent}>
          {nextSteps.length > 0 ? (
            <ul style={bs.bulletList}>
              {nextSteps.map((item) => <li key={item}>{item}</li>)}
            </ul>
          ) : null}
          {data.final_artifacts.map((artifact) => (
            <div key={`${artifact.issue_key}-${artifact.issue_url}-${artifact.pr_url}`} style={bs.listBlock}>
              <strong>{artifact.issue_key || artifact.title}</strong>
              {artifact.issue_url ? (
                <a href={artifact.issue_url} target="_blank" rel="noreferrer" style={bs.link}>
                  {artifact.issue_url}
                </a>
              ) : null}
              {artifact.pr_url ? (
                <a href={artifact.pr_url} target="_blank" rel="noreferrer" style={bs.link}>
                  {artifact.pr_url}
                </a>
              ) : null}
            </div>
          ))}
        </div>
      ),
    },
  ];

  return (
    <div style={bs.panel}>
      <div style={bs.header}>
        <h3 style={bs.title}>{data.refined_goal || data.feature_request || "Task Creator"}</h3>
        <p style={bs.phase}>Current step: {humanizeTaskCreatorPhase(data.phase)}</p>
        <p style={bs.phase}>Ready for delivery: {readinessPct}%</p>
        <div style={bs.progressBar}>
          <div style={{ ...bs.progressFill, width: `${readinessPct}%` }} />
        </div>
        {!data.readiness.ready_for_ticket && data.readiness.missing_information.length > 0 ? (
          <div style={bs.noticeBox}>
            Still deciding: {data.readiness.missing_information.slice(0, 3).join(", ")}
          </div>
        ) : null}
        {data.readiness.blockers.length > 0 ? (
          <div style={bs.warningBox}>
            Needs attention: {data.readiness.blockers.slice(0, 3).join(", ")}
          </div>
        ) : null}
        {data.questions_pending.length > 0 ? (
          <div style={bs.noticeBox}>
            Please answer the current question in the chat.
          </div>
        ) : null}
        {data.action_decision_required ? (
          <div style={bs.noticeBox}>
            Final choice: create Jira ticket(s) for developers or let Aline AI Core implement the change and open a PR.
          </div>
        ) : null}
        {data.final_artifact?.issue_key || data.final_artifact?.issue_url ? (
          <div style={bs.noticeBox}>
            Completed: {data.final_artifact.issue_key || data.final_artifact.title}
          </div>
        ) : null}
      </div>
      <div style={bs.sections}>
        {sections.map((sec) => (
          <div key={sec.id} style={bs.section}>
            <div style={bs.sectionHeader}>
              <span
                style={{
                  ...bs.sectionDot,
                  background: sec.filled ? "#4fe3a4" : "#ff5965",
                }}
              />
              <span style={bs.sectionLabel}>{sec.label}</span>
            </div>
            {sec.filled ? sec.content : (
              <p style={bs.emptySection}>Nothing captured yet.</p>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}

const bs = {
  panel: {
    height: "100%",
    overflowY: "auto" as const,
    padding: 4,
  },
  header: {
    marginBottom: 16,
    paddingBottom: 14,
    borderBottom: "1px solid rgba(227, 0, 15, 0.08)",
  },
  title: {
    margin: "0 0 4px",
    fontSize: "1.1rem",
    fontWeight: 700,
    letterSpacing: "-0.02em",
  },
  phase: {
    margin: "0 0 10px",
    fontSize: "0.78rem",
    color: "#8d8681",
  },
  progressBar: {
    height: 4,
    background: "rgba(227, 0, 15, 0.08)",
    borderRadius: 2,
    overflow: "hidden" as const,
  },
  progressFill: {
    height: "100%",
    background: "linear-gradient(90deg, #ff5965, #c71d46)",
    borderRadius: 2,
    transition: "width 0.5s ease",
  },
  sections: {
    display: "flex",
    flexDirection: "column" as const,
    gap: 10,
  },
  section: {
    background: "#fff",
    border: "1px solid rgba(227, 0, 15, 0.08)",
    borderRadius: 16,
    padding: "12px 14px",
  },
  sectionHeader: {
    display: "flex",
    alignItems: "center",
    gap: 8,
    marginBottom: 6,
  },
  sectionDot: {
    width: 8,
    height: 8,
    borderRadius: "50%",
    flexShrink: 0,
  },
  sectionLabel: {
    fontSize: "0.82rem",
    fontWeight: 600,
    color: "#1e1b1a",
  },
  sectionContent: {
    display: "flex",
    flexDirection: "column" as const,
    gap: 4,
    fontSize: "0.82rem",
    color: "#5c5652",
  },
  emptySection: {
    margin: 0,
    fontSize: "0.75rem",
    color: "#8d8681",
    fontStyle: "italic" as const,
  },
  fieldRow: {
    display: "flex",
    gap: 6,
    fontSize: "0.82rem",
  },
  fieldLabel: {
    fontWeight: 600,
    color: "#7a7370",
    flexShrink: 0,
  },
  bodyText: {
    margin: 0,
    fontSize: "0.82rem",
    color: "#5c5652",
    lineHeight: 1.5,
  },
  subHeader: {
    margin: "6px 0 0",
    fontSize: "0.76rem",
    fontWeight: 700,
    color: "#8d8681",
    textTransform: "uppercase" as const,
    letterSpacing: "0.04em",
  },
  listBlock: {
    display: "flex",
    flexDirection: "column" as const,
    gap: 4,
  },
  bulletList: {
    margin: 0,
    paddingLeft: 16,
    fontSize: "0.82rem",
    color: "#5c5652",
  },
  noticeBox: {
    marginTop: 10,
    padding: "8px 10px",
    borderRadius: 8,
    background: "rgba(0, 152, 100, 0.08)",
    color: "#0c6b49",
    fontSize: "0.78rem",
    fontWeight: 600,
  },
  warningBox: {
    marginTop: 8,
    padding: "8px 10px",
    borderRadius: 8,
    background: "rgba(227, 0, 15, 0.08)",
    color: "#b0000d",
    fontSize: "0.78rem",
    fontWeight: 600,
  },
  link: {
    color: "#b0000d",
    textDecoration: "none",
    fontSize: "0.78rem",
    overflowWrap: "anywhere" as const,
  },
} as const;
