import { useEffect, useMemo, useRef, useState } from "react";

import BranchSelector from "./components/BranchSelector";
import CapItem from "./components/CapItem";
import DocumentDownloadActions from "./components/DocumentDownloadActions";
import MarkdownRenderer from "./components/MarkdownRenderer";
import TaskCreatorPanel from "./components/TaskCreatorPanel";
import {
  connectRepoWithBranch,
  fetchHealth,
  sendChatMessage,
  transcribeAudio,
} from "./api/client";
import { s } from "./styles/appStyles";
import type {
  ChatMessage,
  FollowUpData,
  RepoWorkspace,
  TaskCreatorQuestion,
  TaskCreatorState,
  TimelineEvent,
} from "./types";
import { buildLoadingMessages, getErrorMessage } from "./utils/chatUi";

const ALINE_ASSETS = {
  default: "/zustimmend_unten_rechts.png",
  friendly: "/freundlich_winkend_oben.png",
  curious: "/neugierig_unten.png",
  thoughtful: "/nachdenklich_oben_links.png",
  calm: "/ruhig_oben_rechts.png",
  excited: "/begeistert_mit_idee_unten.png",
  concerned: "/besorgt_mit_laptop_oben.png",
  error: "/traurig_mit_fehler_unten_links.png",
  notes: "/write-notes-gif.gif",
  idea: "/get-idea-gif.gif",
} as const;

const ALINE_HEADER_IMAGE = "/freundlich_winkend_oben.png";
const FINANZ_INFORMATIK_LOGO = "/finanzinformatik-logo.jpg";

export default function App() {
  const [isCompact, setIsCompact] = useState(() => window.innerWidth < 980);
  const [repoInput, setRepoInput] = useState("");
  const [workspace, setWorkspace] = useState<RepoWorkspace | null>(null);
  const [branches, setBranches] = useState<string[]>([]);
  const [seededPrompts, setSeededPrompts] = useState<string[]>([]);
  const [connectLoading, setConnectLoading] = useState(false);
  const [branchLoading, setBranchLoading] = useState(false);
  const [branchMenuOpen, setBranchMenuOpen] = useState(false);
  const [branchFilter, setBranchFilter] = useState("");
  const [connectError, setConnectError] = useState("");
  const [taskCreatorData, setTaskCreatorData] = useState<TaskCreatorState | null>(null);

  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [chatInput, setChatInput] = useState("");
  const [chatLoading, setChatLoading] = useState(false);
  const [isRecording, setIsRecording] = useState(false);
  const [isTranscribing, setIsTranscribing] = useState(false);
  const [loadingHintIndex, setLoadingHintIndex] = useState(0);

  const chatEndRef = useRef<HTMLDivElement>(null);
  const branchMenuRef = useRef<HTMLDivElement>(null);
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const mediaStreamRef = useRef<MediaStream | null>(null);
  const chunksRef = useRef<Blob[]>([]);

  useEffect(() => {
    const handleResize = () => setIsCompact(window.innerWidth < 980);
    window.addEventListener("resize", handleResize);
    return () => window.removeEventListener("resize", handleResize);
  }, []);

  useEffect(() => () => {
    mediaStreamRef.current?.getTracks().forEach((track) => track.stop());
  }, []);

  useEffect(() => {
    if (!branchMenuOpen) {
      return;
    }

    const handlePointerDown = (event: MouseEvent) => {
      if (!branchMenuRef.current?.contains(event.target as Node)) {
        setBranchMenuOpen(false);
      }
    };

    document.addEventListener("mousedown", handlePointerDown);
    return () => document.removeEventListener("mousedown", handlePointerDown);
  }, [branchMenuOpen]);

  useEffect(() => {
    const loadHealth = async () => {
      try {
        const response = await fetchHealth();
        setRepoInput((current) => current || response.target_demo_repo);
      } catch {
        // The experience should still work without surfacing backend health details in the UI.
      }
    };
    void loadHealth();
  }, []);

  // Auto-scroll to bottom on new messages
  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, chatLoading]);

  const loadingMessages = useMemo(
    () => buildLoadingMessages(messages, taskCreatorData),
    [messages, taskCreatorData],
  );

  useEffect(() => {
    if (!chatLoading) {
      setLoadingHintIndex(0);
      return;
    }
    const interval = window.setInterval(() => {
      setLoadingHintIndex((current) => (current + 1) % Math.max(loadingMessages.length, 1));
    }, 2600);
    return () => window.clearInterval(interval);
  }, [chatLoading, loadingMessages.length]);

  const handleConnect = async (targetBranch: string | null = null) => {
    if (!repoInput.trim()) return;
    if (targetBranch) {
      setBranchLoading(true);
    } else {
      setConnectLoading(true);
    }
    setConnectError("");
    try {
      const response = await connectRepoWithBranch(repoInput.trim(), targetBranch);
      setWorkspace(response.workspace);
      setBranches(response.branches);
      setSeededPrompts(response.seeded_prompts);
      setMessages([]);
      setTaskCreatorData(null);
      setBranchMenuOpen(false);
      setBranchFilter("");
    } catch (error) {
      setConnectError(getErrorMessage(error));
    } finally {
      setConnectLoading(false);
      setBranchLoading(false);
    }
  };

  const handleSendMessage = async (message: string, isFollowup: boolean = false) => {
    if (!message.trim()) return;
    const text = message.trim();
    setChatLoading(true);
    setChatInput("");
    setMessages((current) => [
      ...current,
      { id: crypto.randomUUID(), role: "user", content: text },
    ]);
    try {
      const response = await sendChatMessage(
        text,
        workspace?.repo_url ?? null,
        workspace?.selected_branch ?? null,
        isFollowup,
      );
      const assistantMsg: ChatMessage = {
        id: crypto.randomUUID(),
        role: "assistant",
        content: response.reply,
        citations: response.citations,
        repoSha: response.repo_sha ?? undefined,
        intent: response.intent,
        prUrl: response.pr_url,
        branchName: response.branch_name,
        events: response.events as TimelineEvent[] | null,
        confidence: response.confidence,
        filesRead: response.files_read,
        totalFilesInRepo: response.total_files_in_repo,
        followup: response.followup ?? undefined,
        activeFlow: response.active_flow ?? undefined,
        detectedIntent: response.detected_intent ?? undefined,
        taskCreator: response.task_creator ?? undefined,
        finalArtifact: response.final_artifact ?? undefined,
        finalArtifacts: response.final_artifacts ?? undefined,
      };
      setMessages((current) => [...current, assistantMsg]);

      if (response.task_creator) {
        setTaskCreatorData(response.task_creator);
      }
      if (response.active_flow !== "task_creator" && taskCreatorData?.active) {
        setTaskCreatorData(null);
      }

      // If the response included a connect or a new SHA, update the workspace
      if (response.repo_sha && workspace) {
        setWorkspace((current) =>
          current ? { ...current, last_seen_sha: response.repo_sha! } : current,
        );
      }
      // If the chat connected a repo, refresh workspace
      if (response.intent === "repo_connect" && response.repo_sha) {
        // Re-connect to refresh workspace state
        try {
          const connectResp = await connectRepoWithBranch(
            repoInput.trim() || workspace?.repo_url || "",
            workspace?.selected_branch ?? null,
          );
          setWorkspace(connectResp.workspace);
          setBranches(connectResp.branches);
          setSeededPrompts(connectResp.seeded_prompts);
        } catch {
          // Workspace will be updated on next explicit connect
        }
      }
    } catch (error) {
      setMessages((current) => [
        ...current,
        {
          id: crypto.randomUUID(),
          role: "assistant",
          content: `Error: ${getErrorMessage(error)}`,
          intent: "error",
        },
      ]);
    } finally {
      setChatLoading(false);
    }
  };

  const handleChipClick = (prompt: string) => {
    void handleSendMessage(prompt);
  };

  const handleTaskCreatorChoice = (answer: string) => {
    void handleSendMessage(answer);
  };

  const stopVoiceStream = () => {
    mediaRecorderRef.current?.stop();
    mediaRecorderRef.current = null;
    mediaStreamRef.current?.getTracks().forEach((track) => track.stop());
    mediaStreamRef.current = null;
    setIsRecording(false);
  };

  const handleVoiceInput = async () => {
    if (!repoReady || chatLoading || isTranscribing) {
      return;
    }

    if (isRecording) {
      stopVoiceStream();
      return;
    }

    if (typeof window === "undefined" || !navigator.mediaDevices?.getUserMedia) {
      return;
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      mediaStreamRef.current = stream;
      chunksRef.current = [];
      const recorder = new MediaRecorder(stream, {
        mimeType: MediaRecorder.isTypeSupported("audio/webm;codecs=opus")
          ? "audio/webm;codecs=opus"
          : "audio/webm",
      });
      recorder.ondataavailable = (event) => {
        if (event.data.size > 0) {
          chunksRef.current.push(event.data);
        }
      };
      recorder.onstop = async () => {
        const blob = new Blob(chunksRef.current, { type: recorder.mimeType });
        chunksRef.current = [];
        mediaStreamRef.current?.getTracks().forEach((track) => track.stop());
        mediaStreamRef.current = null;
        setIsRecording(false);
        if (blob.size < 1000) {
          return;
        }
        setIsTranscribing(true);
        try {
          const text = await transcribeAudio(blob);
          if (text) {
            setChatInput((current) => (current ? `${current} ${text}` : text));
          }
        } catch (error) {
          console.error("Transcription failed:", error);
        } finally {
          setIsTranscribing(false);
        }
      };
      mediaRecorderRef.current = recorder;
      recorder.start();
      setIsRecording(true);
    } catch (error) {
      console.error("Microphone access denied:", error);
    }
  };

  const handleBranchSelect = async (branch: string) => {
    if (!workspace || branch === (workspace.selected_branch || workspace.default_branch)) {
      setBranchMenuOpen(false);
      return;
    }
    await handleConnect(branch);
  };

  const handleClearChat = async () => {
    if (chatLoading) return;
    setChatLoading(true);
    try {
      await sendChatMessage(
        "reset",
        workspace?.repo_url ?? null,
        workspace?.selected_branch ?? null,
        false,
      );
      setMessages([]);
      setTaskCreatorData(null);
      setChatInput("");
    } catch (error) {
      setMessages((current) => [
        ...current,
        {
          id: crypto.randomUUID(),
          role: "assistant",
          content: `Could not clear the chat: ${getErrorMessage(error)}`,
          intent: "error",
        },
      ]);
    } finally {
      setChatLoading(false);
    }
  };

  const handleFollowUpSubmit = (msgId: string, answers: Record<string, string>) => {
    const msg = messages.find((m) => m.id === msgId);
    if (!msg?.followup) return;
    const formatted = msg.followup.clarifications
      .filter((c) => answers[c.id])
      .map((c) => `${c.question} → ${answers[c.id]}`)
      .join("\n");
    const fullMessage = `Re: "${msg.followup.original_message}"\n${formatted}`;
    setMessages((prev) =>
      prev.map((m) =>
        m.id === msgId ? { ...m, followupSubmitted: true, followupAnswers: answers } : m
      )
    );
    void handleSendMessage(fullMessage, true);
  };

  const filteredBranches = branches.filter((branch) =>
    branch.toLowerCase().includes(branchFilter.trim().toLowerCase()),
  );
  const repoReady = Boolean(workspace) && !connectLoading && !branchLoading;
  const composerDisabled = chatLoading || !repoReady;
  const composerNote = !workspace
    ? "Connect a repository first to start the chat."
    : branchLoading
      ? "The workspace is reconnecting to the selected branch."
      : connectLoading
        ? "Aline AI Core is connecting to the repository."
        : "";
  const voiceNote = isRecording
    ? "Recording... click the microphone again to stop."
    : isTranscribing
      ? "Transcribing your voice input..."
      : "";
  const selectedBranch = workspace?.selected_branch || workspace?.default_branch || "main";
  const activeLoadingMessage = loadingMessages[loadingHintIndex] || "Aline is preparing your answer.";
  const repoDescription = workspace
    ? "Your active GitHub workspace is ready. You can reconnect to a different repository or switch branches below."
    : "Paste a GitHub repository URL to start Aline's workspace and unlock the chat.";

  return (
    <div style={s.shell}>
      <div className="aline-scene" aria-hidden="true">
        <div className="aline-grid" />
        <div className="aline-orb aline-orb-1" />
        <div className="aline-orb aline-orb-2" />
        <div className="aline-orb aline-orb-3" />
        <div className="aline-beam" />
      </div>
      {/* -- Top Header Bar -- */}
      <header style={s.topBar}>
        <div style={s.topBarInner}>
          <div style={s.logoArea}>
            <div style={s.headerPortrait}>
              <img src={ALINE_HEADER_IMAGE} alt="Aline" style={s.headerPortraitImage} />
            </div>
            <div>
              <h1 style={s.logoTitle}>Aline AI Core</h1>
              <p style={s.logoSub}>AI Collaboration Platform For Business And Developers</p>
            </div>
          </div>
          <div style={s.headerRight}>
            <div style={s.headerPresence}>
              <span style={s.headerPresenceDot} />
              <span style={s.headerPresenceText}>
                {workspace ? `Connected to ${workspace.repo_full_name}` : "Connect a repository to begin"}
              </span>
            </div>
            <div style={s.partnerBadge}>
              <img
                src={FINANZ_INFORMATIK_LOGO}
                alt="Finanz Informatik"
                style={s.partnerLogo}
              />
            </div>
          </div>
        </div>
      </header>

      <div style={isCompact ? s.layoutCompact : s.layout}>
        {/* -- Left Sidebar -- */}
        <aside style={isCompact ? s.sidebarCompact : s.sidebar} className="animate-slide-left">
          {/* Repo connect */}
          <div
            style={{
              ...s.card,
              position: "relative",
              zIndex: branchMenuOpen ? 30 : 2,
              overflow: "visible",
            }}
            className="glass-card animate-fade-in-up"
          >
            <p style={s.cardLabel}>Repository</p>
            <div style={s.repoIntro}>
              <p style={s.repoTitle}>GitHub workspace</p>
              <p style={s.repoText}>{repoDescription}</p>
            </div>
            <div style={s.inputRow}>
              <input
                value={repoInput}
                onChange={(e) => setRepoInput(e.target.value)}
                placeholder="https://github.com/owner/repo"
                style={s.input}
                onKeyDown={(e) => e.key === "Enter" && void handleConnect()}
              />
              <button
                onClick={() => void handleConnect()}
                disabled={connectLoading || branchLoading}
                className="btn-primary"
                style={{ ...s.btnPrimary, ...s.repoConnectButton }}
              >
                {connectLoading ? <span className="spinner" /> : "Connect"}
              </button>
            </div>
            {workspace ? (
              <div style={s.repoConnectedBox}>
                <div style={s.repoConnectedTop}>
                  <div>
                    <p style={s.repoMetaLabel}>Connected repository</p>
                    <p style={s.repoMetaValue}>{workspace.repo_full_name}</p>
                  </div>
                  <span style={s.liveBadge}>Live</span>
                </div>
                <BranchSelector
                  branches={filteredBranches}
                  allBranchCount={branches.length}
                  branchFilter={branchFilter}
                  containerRef={branchMenuRef}
                  loading={branchLoading}
                  open={branchMenuOpen}
                  selectedBranch={selectedBranch}
                  showSearch={branches.length > 5}
                  onFilterChange={setBranchFilter}
                  onSelect={(branch) => void handleBranchSelect(branch)}
                  onToggle={() => setBranchMenuOpen((current) => !current)}
                />
              </div>
            ) : null}
            {connectError && <p style={s.errorText}>{connectError}</p>}
          </div>

          {/* Capabilities hint */}
          <div style={s.card} className="glass-card animate-fade-in-up animate-delay-1">
            <p style={s.cardLabel}>What Aline Can Do</p>
            <div style={s.capGrid}>
              <CapItem icon="chat" text="Answer questions about the codebase" />
              <CapItem icon="hammer" text="Create PRs from requirements" />
              <CapItem icon="clipboard" text="Create Jira tickets via MCP" />
              <CapItem icon="clipboard" text="Show recent changes & timeline" />
              <CapItem icon="file" text="Generate documentation on demand" />
            </div>
          </div>
        </aside>

        {/* -- Main Area: Chat + optional Flow Panel -- */}
        <div style={taskCreatorData?.active ? s.splitLayout : s.singleLayout}>
        <main style={taskCreatorData?.active ? s.mainSplit : s.main} className="animate-slide-right">
          <div style={s.chatContainer} className="animate-scale-in">
            <div style={s.chatHeader}>
              <div>
                <p style={s.chatHeaderLabel}>Main chat</p>
                <p style={s.chatHeaderTitle}>Conversation with Aline</p>
              </div>
              <button
                onClick={() => void handleClearChat()}
                disabled={chatLoading || (messages.length === 0 && !taskCreatorData?.active)}
                style={s.btnSecondary}
              >
                Clear chat
              </button>
            </div>
            <div style={s.chatArea}>
              {messages.length === 0 ? (
                <div style={s.welcomeArea} className="animate-fade-in">
                  <div style={s.welcomeOrb}>
                    <div style={s.emptyIcon}><Icon name="bridge" size={44} /></div>
                  </div>
                  <h2 style={s.welcomeTitle}>Aline is ready</h2>
                  <p style={s.welcomeDesc}>
                    Aline is your guide in Aline AI Core. Ask about the codebase,
                    refine a feature, generate documentation, or hand work off as Jira tickets or a PR in a more personal chat flow.
                  </p>
                  {workspace && seededPrompts.length > 0 && (
                    <div style={s.promptChips}>
                      {seededPrompts.map((p) => (
                        <button
                          key={p}
                          className="prompt-chip"
                          style={s.chip}
                          onClick={() => handleChipClick(p)}
                        >
                          {p}
                        </button>
                      ))}
                    </div>
                  )}
                  {!workspace && (
                    <p style={s.welcomeHint}>
                      Connect a repository using the sidebar to get started.
                    </p>
                  )}
                </div>
              ) : (
                <>
                  {messages.map((msg, i) => (
                    <div
                      key={msg.id}
                      className="animate-fade-in-up"
                      style={{
                        ...(msg.role === "user" ? s.msgRowUser : s.msgRowAssistant),
                        animationDelay: `${i * 0.03}s`,
                      }}
                    >
                      {msg.role === "assistant" ? (
                        <>
                          <AssistantAvatar
                            mood={getAlineMood(msg)}
                            size={56}
                          />
                          <div style={s.msgAssistant}>
                            <div style={s.msgHeaderAssistant}>
                              <p style={s.msgRole}>Aline</p>
                              <span style={s.msgRoleSub}>Aline AI Core guide</span>
                            </div>
                            <MarkdownRenderer content={msg.content} />
                            {msg.intent === "documentation" && (
                              <DocumentDownloadActions
                                markdown={msg.content}
                                repoName={workspace?.repo_full_name || "bridgeai-docs"}
                              />
                            )}
                            {msg.prUrl && (
                              <a
                                href={msg.prUrl}
                                target="_blank"
                                rel="noreferrer"
                                className="pr-link"
                                style={s.prLink}
                              >
                                Open Pull Request &#8599;
                              </a>
                            )}
                            {msg.finalArtifact?.issue_url && (
                              <a
                                href={msg.finalArtifact.issue_url}
                                target="_blank"
                                rel="noreferrer"
                                className="pr-link"
                                style={s.prLink}
                              >
                                Open Jira Ticket &#8599;
                              </a>
                            )}
                            {msg.finalArtifacts && msg.finalArtifacts.length > 1 && (
                              <div style={s.inlineTimeline}>
                                {msg.finalArtifacts.map((artifact) => (
                                  artifact.issue_url ? (
                                    <a
                                      key={`${artifact.issue_key}-${artifact.issue_url}`}
                                      href={artifact.issue_url}
                                      target="_blank"
                                      rel="noreferrer"
                                      style={s.secondaryLink}
                                    >
                                      {artifact.issue_key || artifact.title}
                                    </a>
                                  ) : null
                                ))}
                              </div>
                            )}
                            {msg.events && msg.events.length > 0 && (
                              <div style={s.inlineTimeline}>
                                {(msg.events as TimelineEvent[]).map((ev) => (
                                  <div
                                    key={`${ev.sha_or_pr}-${ev.created_at}`}
                                    className="timeline-card"
                                    style={s.inlineTimelineCard}
                                  >
                                    <div style={s.timelineTop}>
                                      <p style={s.timelineTitle}>{ev.title}</p>
                                      <span style={s.eventTag}>{ev.event_type}</span>
                                    </div>
                                    <p style={s.timelineMeta}>{formatTimestamp(ev.created_at)}</p>
                                    <p style={{ margin: "4px 0 0", lineHeight: 1.6, fontSize: "0.88rem" }}>
                                      {ev.business_summary}
                                    </p>
                                  </div>
                                ))}
                              </div>
                            )}
                            {msg.citations && msg.citations.length > 0 && (
                              <p style={s.citation}>Sources: {msg.citations.join(", ")}</p>
                            )}
                            {msg.confidence != null && msg.confidence > 0 && (
                              <p style={s.confidenceBadge}>
                                Confidence: {Math.round(msg.confidence * 100)}%
                              </p>
                            )}
                            {msg.filesRead && msg.filesRead.length > 0 && (
                              <div style={s.filesReadBox}>
                                <p style={s.filesReadHeader}>
                                  Read {msg.filesRead.length} of {msg.totalFilesInRepo ?? "?"} files
                                </p>
                                <div style={s.filesReadList}>
                                  {msg.filesRead.map((f) => (
                                    <span key={f} style={s.filesReadTag}>{f}</span>
                                  ))}
                                </div>
                              </div>
                            )}
                            {msg.followup && msg.followup.clarifications.length > 0 && (
                              <FollowUpButtons
                                data={msg.followup}
                                msgId={msg.id}
                                submitted={msg.followupSubmitted ?? false}
                                savedAnswers={msg.followupAnswers}
                                onSubmit={handleFollowUpSubmit}
                                disabled={chatLoading}
                              />
                            )}
                            {msg.taskCreator?.active && (
                              <TaskCreatorChoiceCard
                                question={msg.taskCreator.questions_pending[0]}
                                actionOptions={msg.taskCreator.action_decision_required ? msg.taskCreator.action_options : undefined}
                                disabled={chatLoading}
                                onSubmit={handleTaskCreatorChoice}
                              />
                            )}
                            {msg.repoSha && (
                              <p style={s.sha}>Snapshot {shortSha(msg.repoSha)}</p>
                            )}
                          </div>
                        </>
                      ) : (
                        <div style={s.msgUser}>
                          <p style={s.msgRole}>You</p>
                          <p style={s.msgBody}>{msg.content}</p>
                        </div>
                      )}
                    </div>
                  ))}
                </>
              )}
              {chatLoading && (
                <div style={s.msgRowAssistant} className="animate-fade-in">
                  <AssistantAvatar mood="notes" size={56} />
                  <div style={s.msgAssistant}>
                    <div style={s.msgHeaderAssistant}>
                      <p style={s.msgRole}>Aline</p>
                      <span style={s.msgRoleSub}>thinking</span>
                    </div>
                    <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
                      <span className="spinner" />
                      <span style={s.muted}>{activeLoadingMessage}</span>
                    </div>
                  </div>
                </div>
              )}
              <div ref={chatEndRef} />
            </div>
            <div style={s.composer}>
              <div style={s.composerMain}>
                <input
                  value={chatInput}
                  onChange={(e) => setChatInput(e.target.value)}
                  placeholder={
                    repoReady
                      ? "Ask anything about the codebase, request a PR, generate docs..."
                      : "Connect a repository first"
                  }
                  style={s.composerInput}
                  disabled={composerDisabled}
                  onKeyDown={(e) => e.key === "Enter" && void handleSendMessage(chatInput)}
                />
                {composerNote || voiceNote ? (
                  <p style={s.composerNote}>{composerNote || voiceNote}</p>
                ) : null}
              </div>
              <button
                onClick={() => void handleVoiceInput()}
                disabled={composerDisabled || isTranscribing}
                className="btn-send"
                style={{
                  ...s.btnVoice,
                  ...(isRecording ? s.btnVoiceActive : {}),
                  ...(composerDisabled || isTranscribing ? s.btnSendDisabled : {}),
                }}
                title={isRecording ? "Stop recording" : "Record voice input"}
              >
                <Icon name={isRecording ? "stop" : "mic"} size={18} />
              </button>
              <button
                onClick={() => void handleSendMessage(chatInput)}
                disabled={composerDisabled || isRecording || isTranscribing}
                className="btn-send"
                style={{
                  ...s.btnSend,
                  ...(composerDisabled || isRecording || isTranscribing ? s.btnSendDisabled : {}),
                }}
              >
                <Icon name="send" size={18} />
              </button>
            </div>
          </div>
        </main>

        {/* -- Task Creator Panel (right side when active) -- */}
        {taskCreatorData?.active && (
          <aside style={s.taskCreatorPanel} className="animate-slide-right">
            <TaskCreatorPanel data={taskCreatorData} />
          </aside>
        )}
        </div>
      </div>
    </div>
  );
}

/* -- Small Components -- */

type AlineMood = keyof typeof ALINE_ASSETS;

function getAlineMood(message: ChatMessage): AlineMood {
  const content = message.content.toLowerCase();
  if (message.intent === "error" || content.startsWith("error:")) {
    return "error";
  }
  if (message.prUrl || message.finalArtifact?.issue_url || message.finalArtifacts?.length) {
    return "excited";
  }
  if (message.intent === "documentation") {
    return "notes";
  }
  if (message.taskCreator?.active && message.taskCreator.action_decision_required) {
    return "idea";
  }
  if (message.taskCreator?.active && message.taskCreator.questions_pending.length > 0) {
    return "curious";
  }
  if (message.detectedIntent === "code_explanation" || message.intent === "repo_question") {
    return "thoughtful";
  }
  if (message.intent === "repo_connect") {
    return "friendly";
  }
  if (content.includes("risk") || content.includes("blocker") || content.includes("warning")) {
    return "concerned";
  }
  if (content.includes("idea") || content.includes("option") || content.includes("recommend")) {
    return "idea";
  }
  if (content.includes("ready") || content.includes("created") || content.includes("complete")) {
    return "excited";
  }
  return "default";
}

function AssistantAvatar({ mood, size = 52 }: { mood: AlineMood; size?: number }) {
  return (
    <div style={{ ...s.avatarFrame, width: size, height: size }}>
      <img
        src={ALINE_ASSETS[mood]}
        alt="Aline"
        style={s.avatarImage}
      />
    </div>
  );
}

function FollowUpButtons({
  data,
  msgId,
  submitted,
  savedAnswers,
  onSubmit,
  disabled,
}: {
  data: FollowUpData;
  msgId: string;
  submitted: boolean;
  savedAnswers?: Record<string, string>;
  onSubmit: (msgId: string, answers: Record<string, string>) => void;
  disabled: boolean;
}) {
  const [answers, setAnswers] = useState<Record<string, string>>(savedAnswers ?? {});
  const allAnswered = data.clarifications.every((c) => answers[c.id]);

  return (
    <div style={{ marginTop: 12 }}>
      {data.clarifications.map((c) => (
        <div key={c.id} style={{ marginBottom: 12 }}>
          <p style={{ fontSize: "0.88rem", fontWeight: 600, marginBottom: 6, color: "#1e1b1a" }}>
            {c.question}
          </p>
          <div style={{ display: "flex", flexWrap: "wrap" as const, gap: 8 }}>
            {c.options.map((option) => (
              <button
                key={option}
                onClick={() => setAnswers((prev) => ({ ...prev, [c.id]: option }))}
                disabled={disabled || submitted}
                className="prompt-chip"
                style={{
                  border: answers[c.id] === option
                    ? "1px solid rgba(227, 0, 15, 0.24)"
                    : "1px solid rgba(227, 0, 15, 0.12)",
                  borderRadius: 999,
                  padding: "6px 14px",
                  background: answers[c.id] === option
                    ? "linear-gradient(135deg, #e3000f 0%, #b0000d 100%)"
                    : "#fff",
                  color: answers[c.id] === option ? "#fff" : "#b0000d",
                  fontSize: "0.85rem",
                  fontWeight: 500,
                  cursor: disabled || submitted ? "default" : "pointer",
                  opacity: disabled || submitted ? 0.6 : 1,
                  fontFamily: "inherit",
                }}
              >
                {option}
              </button>
            ))}
          </div>
        </div>
      ))}
      {allAnswered && !submitted && (
        <button
          onClick={() => onSubmit(msgId, answers)}
          disabled={disabled}
          className="btn-primary"
          style={{
            border: "none",
            borderRadius: 14,
            padding: "10px 24px",
            background: "linear-gradient(135deg, #ff5965 0%, #c71d46 100%)",
            color: "#fff",
            fontWeight: 600,
            fontSize: "0.88rem",
            cursor: "pointer",
            fontFamily: "inherit",
            marginTop: 4,
            boxShadow: "0 12px 28px rgba(199, 29, 70, 0.24)",
          }}
        >
          Send
        </button>
      )}
    </div>
  );
}

function TaskCreatorChoiceCard({
  question,
  actionOptions,
  disabled,
  onSubmit,
}: {
  question?: TaskCreatorQuestion;
  actionOptions?: string[];
  disabled: boolean;
  onSubmit: (answer: string) => void;
}) {
  const [customMode, setCustomMode] = useState(false);
  const [customValue, setCustomValue] = useState("");
  const [submitted, setSubmitted] = useState(false);
  const choiceIdentity = actionOptions?.join("|") || question?.id || "";

  const options = actionOptions?.length
    ? actionOptions
    : question?.suggested_answers ?? [];

  useEffect(() => {
    setCustomMode(false);
    setCustomValue("");
    setSubmitted(false);
  }, [choiceIdentity]);

  if ((!question && !actionOptions?.length) || submitted) {
    return null;
  }

  const customLabel = actionOptions?.length ? "Write a different instruction" : "Write my own answer";
  const customPlaceholder = question?.custom_placeholder || "Type your answer";

  return (
    <div style={tc.choiceCard}>
      <p style={tc.choiceLabel}>
        {actionOptions?.length ? "Final delivery choice" : "Quick answer options"}
      </p>
      {actionOptions?.length ? (
        <p style={tc.choiceHelp}>
          Choose whether Aline AI Core should hand work to developers through Jira tickets or implement it directly and open a PR.
        </p>
      ) : null}
      <div style={tc.choiceGrid}>
        {options.slice(0, 2).map((option) => (
          <button
            key={option}
            onClick={() => {
              setSubmitted(true);
              onSubmit(option);
            }}
            disabled={disabled}
            style={tc.choiceButton}
            className="prompt-chip"
          >
            {option}
          </button>
        ))}
        <button
          onClick={() => setCustomMode((current) => !current)}
          disabled={disabled}
          style={tc.choiceButtonSecondary}
          className="prompt-chip"
        >
          {customLabel}
        </button>
      </div>
      {customMode && (
        <div style={tc.customBox}>
          <input
            value={customValue}
            onChange={(e) => setCustomValue(e.target.value)}
            placeholder={customPlaceholder}
            disabled={disabled}
            style={tc.customInput}
          />
          <button
            onClick={() => {
              if (!customValue.trim()) return;
              setSubmitted(true);
              onSubmit(customValue.trim());
            }}
            disabled={disabled || !customValue.trim()}
            style={tc.customSend}
            className="btn-primary"
          >
            Send
          </button>
        </div>
      )}
    </div>
  );
}

const tc = {
  choiceCard: {
    marginTop: 12,
    padding: "14px 16px",
    borderRadius: 18,
    border: "1px solid rgba(227, 0, 15, 0.08)",
    background: "rgba(227, 0, 15, 0.03)",
  },
  choiceLabel: {
    margin: "0 0 10px",
    fontSize: "0.82rem",
    fontWeight: 700,
    color: "#8d8681",
    textTransform: "uppercase" as const,
    letterSpacing: "0.05em",
  },
  choiceGrid: {
    display: "flex",
    flexDirection: "column" as const,
    gap: 8,
  },
  choiceHelp: {
    margin: "0 0 10px",
    fontSize: "0.84rem",
    color: "#5c5652",
    lineHeight: 1.5,
  },
  choiceButton: {
    border: "1px solid rgba(227, 0, 15, 0.1)",
    borderRadius: 14,
    padding: "12px 14px",
    background: "#fff",
    color: "#1e1b1a",
    fontWeight: 600,
    textAlign: "left" as const,
    cursor: "pointer",
    fontFamily: "inherit",
  },
  choiceButtonSecondary: {
    border: "1px dashed rgba(227, 0, 15, 0.22)",
    borderRadius: 14,
    padding: "12px 14px",
    background: "#fff7f6",
    color: "#b0000d",
    fontWeight: 600,
    textAlign: "left" as const,
    cursor: "pointer",
    fontFamily: "inherit",
  },
  customBox: {
    marginTop: 10,
    display: "flex",
    gap: 8,
    alignItems: "center",
  },
  customInput: {
    flex: 1,
    border: "1px solid rgba(227, 0, 15, 0.1)",
    borderRadius: 14,
    padding: "12px 14px",
    fontSize: "0.9rem",
    background: "#fff",
    color: "#1e1b1a",
    fontFamily: "inherit",
  },
  customSend: {
    border: "none",
    borderRadius: 14,
    padding: "12px 16px",
    background: "linear-gradient(135deg, #e3000f 0%, #b0000d 100%)",
    color: "#fff",
    fontWeight: 600,
    cursor: "pointer",
    fontFamily: "inherit",
  },
} as const;

function Icon({ name, size = 20 }: { name: string; size?: number }) {
  const props = {
    width: size,
    height: size,
    viewBox: "0 0 24 24",
    fill: "none",
    stroke: "currentColor",
    strokeWidth: 1.5,
    strokeLinecap: "round" as const,
    strokeLinejoin: "round" as const,
  };
  switch (name) {
    case "chat":
      return (
        <svg {...props}>
          <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" />
        </svg>
      );
    case "hammer":
      return (
        <svg {...props}>
          <path d="M15 12l-8.5 8.5c-.83.83-2.17.83-3 0a2.12 2.12 0 0 1 0-3L12 9" />
          <path d="M17.64 15 22 10.64" />
          <path d="m20.91 11.7-1.25-1.25c-.6-.6-.93-1.4-.93-2.25v-.86L16.01 4.6a5.56 5.56 0 0 0-3.94-1.64H9l.92.82A6.18 6.18 0 0 1 12 8.4v1.56l2 2h2.47l2.26 1.91" />
        </svg>
      );
    case "clipboard":
      return (
        <svg {...props}>
          <rect x="8" y="2" width="8" height="4" rx="1" ry="1" />
          <path d="M16 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h2" />
          <path d="M12 11h4" /><path d="M12 16h4" />
          <path d="M8 11h.01" /><path d="M8 16h.01" />
        </svg>
      );
    case "file":
      return (
        <svg {...props}>
          <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
          <polyline points="14 2 14 8 20 8" />
          <line x1="16" y1="13" x2="8" y2="13" />
          <line x1="16" y1="17" x2="8" y2="17" />
        </svg>
      );
    case "send":
      return (
        <svg {...props}>
          <line x1="22" y1="2" x2="11" y2="13" />
          <polygon points="22 2 15 22 11 13 2 9 22 2" />
        </svg>
      );
    case "mic":
      return (
        <svg {...props}>
          <path d="M12 15a3 3 0 0 0 3-3V7a3 3 0 0 0-6 0v5a3 3 0 0 0 3 3z" />
          <path d="M19 11a7 7 0 0 1-14 0" />
          <line x1="12" y1="18" x2="12" y2="22" />
          <line x1="8" y1="22" x2="16" y2="22" />
        </svg>
      );
    case "stop":
      return (
        <svg {...props}>
          <rect x="7" y="7" width="10" height="10" rx="2" />
        </svg>
      );
    case "bridge":
      return (
        <svg {...props} strokeWidth={2}>
          <path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71" />
          <path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71" />
        </svg>
      );
    default:
      return null;
  }
}

/* -- Helpers -- */

function shortSha(sha: string) { return sha.slice(0, 7); }
function formatTimestamp(ts: string) { return new Date(ts).toLocaleString(); }
