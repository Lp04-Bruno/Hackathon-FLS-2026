function Icon({ name, size = 16 }: { name: string; size?: number }) {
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
    default:
      return null;
  }
}

const styles = {
  capItem: {
    display: "flex",
    flexDirection: "column" as const,
    alignItems: "center",
    justifyContent: "center",
    gap: 7,
    padding: "10px 8px",
    borderRadius: 16,
    background: "rgba(227, 0, 15, 0.03)",
    border: "1px solid rgba(227, 0, 15, 0.08)",
    minHeight: 54,
  },
  capIcon: {
    width: 30,
    height: 30,
    borderRadius: 12,
    background: "linear-gradient(135deg, rgba(227, 0, 15, 0.12), rgba(227, 0, 15, 0.04))",
    color: "#e3000f",
    display: "flex",
    alignItems: "center",
    justifyContent: "center",
    flexShrink: 0,
  },
  capText: {
    fontSize: "0.79rem",
    color: "#5c5652",
    lineHeight: 1.4,
    textAlign: "center" as const,
    maxWidth: 128,
  },
} as const;

export default function CapItem({ icon, text }: { icon: string; text: string }) {
  return (
    <div style={styles.capItem}>
      <span style={styles.capIcon}><Icon name={icon} size={16} /></span>
      <span style={styles.capText}>{text}</span>
    </div>
  );
}
