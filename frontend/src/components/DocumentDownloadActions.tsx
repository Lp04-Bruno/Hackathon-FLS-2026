import { downloadMarkdown, downloadPdf } from "../utils/documentExport";

const styles = {
  downloadRow: {
    display: "flex",
    flexWrap: "wrap" as const,
    gap: 8,
    marginTop: 12,
  },
  downloadButton: {
    border: "1px solid rgba(227, 0, 15, 0.12)",
    borderRadius: 12,
    padding: "10px 14px",
    background: "#fff",
    color: "#b0000d",
    fontWeight: 600,
    fontSize: "0.82rem",
    cursor: "pointer",
    fontFamily: "inherit",
  },
} as const;

export default function DocumentDownloadActions({
  markdown,
  repoName,
}: {
  markdown: string;
  repoName: string;
}) {
  const safeRepoName = repoName.split("/").pop()?.replace(/[^a-zA-Z0-9-_]+/g, "-").toLowerCase() || "bridgeai-docs";
  const titleMatch = markdown.match(/^#\s+(.+)$/m);
  const safeTitle = (titleMatch?.[1] || "documentation")
    .replace(/[^a-zA-Z0-9-_]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .toLowerCase();
  const baseName = `${safeRepoName}-${safeTitle || "documentation"}`;

  return (
    <div style={styles.downloadRow}>
      <button
        onClick={() => downloadMarkdown(markdown, `${baseName}.md`)}
        style={styles.downloadButton}
        className="prompt-chip"
      >
        Download .md
      </button>
      <button
        onClick={() => downloadPdf(markdown, `${baseName}.pdf`)}
        style={styles.downloadButton}
        className="prompt-chip"
      >
        Download PDF
      </button>
    </div>
  );
}
