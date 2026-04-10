import { useEffect, useId, useMemo, useRef, useState } from "react";

import mermaid from "mermaid";
import ReactMarkdown from "react-markdown";

interface MarkdownRendererProps {
  content: string;
}

export default function MarkdownRenderer({
  content,
}: MarkdownRendererProps) {
  if (!content) {
    return null;
  }

  const components = useMemo(
    () => ({
      code(props: { inline?: boolean; className?: string; children?: React.ReactNode }) {
        const { inline, className, children, ...rest } = props;
        const raw = String(children ?? "");
        if (!inline && className?.includes("language-mermaid")) {
          return <MermaidBlock chart={raw} />;
        }
        return (
          <code className={className} {...rest}>
            {children}
          </code>
        );
      },
    }),
    [],
  );

  return (
    <div className="markdown-body" style={styles.wrapper}>
      <ReactMarkdown components={components}>{content}</ReactMarkdown>
    </div>
  );
}

function MermaidBlock({ chart }: { chart: string }) {
  const id = useId().replace(/:/g, "");
  const [svg, setSvg] = useState("");
  const [zoom, setZoom] = useState(1);
  const [offset, setOffset] = useState({ x: 18, y: 18 });
  const [dragging, setDragging] = useState(false);
  const [error, setError] = useState("");
  const dragStartRef = useRef<{ x: number; y: number; offsetX: number; offsetY: number } | null>(null);

  useEffect(() => {
    let cancelled = false;
    mermaid.initialize({
      startOnLoad: false,
      securityLevel: "loose",
      theme: "base",
      fontFamily: "Inter, system-ui, sans-serif",
      themeVariables: {
        primaryColor: "#fff3f2",
        primaryTextColor: "#3a2a27",
        primaryBorderColor: "#e3000f",
        lineColor: "#b0000d",
        secondaryColor: "#ffffff",
        tertiaryColor: "#fff8f7",
        clusterBkg: "#fff8f7",
        clusterBorder: "#e3000f",
        mainBkg: "#ffffff",
        edgeLabelBackground: "#ffffff",
        fontSize: "15px",
      },
    });

    const renderChart = async () => {
      try {
        const { svg: rendered } = await mermaid.render(`mermaid-${id}`, chart.trim());
        if (!cancelled) {
          setSvg(rendered);
          setError("");
        }
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Could not render diagram.");
        }
      }
    };

    void renderChart();
    return () => {
      cancelled = true;
    };
  }, [chart, id]);

  useEffect(() => {
    setZoom(1);
    setOffset({ x: 18, y: 18 });
  }, [chart]);

  if (error) {
    return (
      <div style={styles.diagramError}>
        Diagram could not be rendered: {error}
      </div>
    );
  }

  return (
    <div style={styles.diagramCard}>
      <div style={styles.diagramToolbar}>
        <span style={styles.diagramLabel}>Workflow diagram</span>
        <div style={styles.diagramButtons}>
          <button style={styles.zoomButton} onClick={() => setZoom((value) => Math.max(0.5, value - 0.15))}>
            -
          </button>
          <button
            style={styles.zoomButton}
            onClick={() => {
              setZoom(1);
              setOffset({ x: 18, y: 18 });
            }}
          >
            Reset
          </button>
          <button style={styles.zoomButton} onClick={() => setZoom((value) => Math.min(2.6, value + 0.15))}>
            +
          </button>
        </div>
      </div>
      <div style={styles.diagramHelp}>
        Drag to move. Use your mouse wheel to zoom.
      </div>
      <div
        style={{
          ...styles.diagramViewport,
          cursor: dragging ? "grabbing" : "grab",
        }}
        onWheel={(event) => {
          event.preventDefault();
          setZoom((current) => {
            const next = event.deltaY > 0 ? current - 0.12 : current + 0.12;
            return Math.min(2.6, Math.max(0.5, next));
          });
        }}
        onPointerDown={(event) => {
          dragStartRef.current = {
            x: event.clientX,
            y: event.clientY,
            offsetX: offset.x,
            offsetY: offset.y,
          };
          setDragging(true);
        }}
        onPointerMove={(event) => {
          if (!dragStartRef.current) return;
          setOffset({
            x: dragStartRef.current.offsetX + (event.clientX - dragStartRef.current.x),
            y: dragStartRef.current.offsetY + (event.clientY - dragStartRef.current.y),
          });
        }}
        onPointerUp={() => {
          dragStartRef.current = null;
          setDragging(false);
        }}
        onPointerLeave={() => {
          dragStartRef.current = null;
          setDragging(false);
        }}
      >
        <div
          style={{
            ...styles.diagramInner,
            transform: `translate(${offset.x}px, ${offset.y}px) scale(${zoom})`,
          }}
          dangerouslySetInnerHTML={{ __html: svg }}
        />
      </div>
    </div>
  );
}

const styles = {
  wrapper: {
    color: "#3f3834",
    lineHeight: 1.7,
    fontSize: "0.95rem",
  },
  diagramCard: {
    margin: "10px 0",
    borderRadius: 18,
    border: "1px solid rgba(227, 0, 15, 0.14)",
    background: "linear-gradient(180deg, rgba(255,255,255,0.98) 0%, rgba(255,248,246,0.97) 100%)",
    boxShadow: "0 18px 36px rgba(120, 64, 55, 0.08)",
    overflow: "hidden" as const,
  },
  diagramToolbar: {
    display: "flex",
    justifyContent: "space-between",
    alignItems: "center",
    gap: 12,
    padding: "11px 14px",
    borderBottom: "1px solid rgba(227, 0, 15, 0.08)",
    background: "linear-gradient(90deg, rgba(227, 0, 15, 0.06) 0%, rgba(255,255,255,0.82) 100%)",
  },
  diagramLabel: {
    fontSize: "0.8rem",
    fontWeight: 700,
    color: "#7d201f",
    textTransform: "uppercase" as const,
    letterSpacing: "0.05em",
  },
  diagramButtons: {
    display: "flex",
    gap: 6,
  },
  zoomButton: {
    border: "1px solid rgba(227, 0, 15, 0.14)",
    borderRadius: 10,
    background: "#fff",
    color: "#b0000d",
    fontWeight: 700,
    padding: "6px 10px",
    cursor: "pointer",
  },
  diagramHelp: {
    padding: "8px 14px 0",
    fontSize: "0.78rem",
    color: "#8d8681",
  },
  diagramViewport: {
    overflow: "hidden" as const,
    padding: 0,
    maxHeight: 420,
    minHeight: 280,
    background: "radial-gradient(circle at top, rgba(227,0,15,0.05) 0%, rgba(255,255,255,1) 42%)",
    backgroundImage:
      "linear-gradient(rgba(227,0,15,0.04) 1px, transparent 1px), linear-gradient(90deg, rgba(227,0,15,0.04) 1px, transparent 1px)",
    backgroundSize: "28px 28px",
    touchAction: "none" as const,
  },
  diagramInner: {
    transformOrigin: "top left",
    width: "max-content",
    minWidth: "100%",
    minHeight: "100%",
  },
  diagramError: {
    margin: "10px 0",
    padding: "12px 14px",
    borderRadius: 10,
    background: "rgba(227, 0, 15, 0.08)",
    color: "#b02020",
    fontSize: "0.9rem",
  },
} as const;
