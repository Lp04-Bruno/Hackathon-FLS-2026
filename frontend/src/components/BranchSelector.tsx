import type { RefObject } from "react";

const branchStyles = {
  wrapper: {
    width: "100%",
  },
  header: {
    display: "flex",
    justifyContent: "space-between",
    alignItems: "center",
    gap: 12,
    marginBottom: 8,
  },
  label: {
    fontSize: "0.76rem",
    fontWeight: 700,
    letterSpacing: "0.08em",
    textTransform: "uppercase" as const,
    color: "#8d8681",
  },
  counter: {
    fontSize: "0.76rem",
    color: "#8d8681",
  },
  anchor: {
    position: "relative" as const,
    minWidth: 170,
  },
  trigger: {
    width: "100%",
    border: "1px solid rgba(227, 0, 15, 0.12)",
    borderRadius: 16,
    padding: "12px 12px",
    background: "#fff",
    display: "flex",
    alignItems: "center",
    justifyContent: "space-between",
    gap: 10,
    cursor: "pointer",
    fontFamily: "inherit",
  },
  triggerText: {
    color: "#1e1b1a",
    fontSize: "0.84rem",
    fontWeight: 600,
    overflow: "hidden",
    textOverflow: "ellipsis",
    whiteSpace: "nowrap" as const,
  },
  triggerMeta: {
    color: "#e3000f",
    fontSize: "0.74rem",
    fontWeight: 700,
    flexShrink: 0,
  },
  menu: {
    position: "absolute" as const,
    top: "calc(100% + 8px)",
    right: 0,
    width: 270,
    borderRadius: 18,
    border: "1px solid rgba(227, 0, 15, 0.08)",
    background: "linear-gradient(180deg, rgba(255,255,255,0.99) 0%, rgba(255,248,246,0.98) 100%)",
    boxShadow: "0 22px 42px rgba(120, 64, 55, 0.14)",
    padding: 12,
    zIndex: 40,
  },
  search: {
    width: "100%",
    border: "1px solid rgba(227, 0, 15, 0.1)",
    borderRadius: 12,
    padding: "10px 12px",
    fontSize: "0.84rem",
    marginBottom: 8,
    background: "#fff",
    color: "#1e1b1a",
    fontFamily: "inherit",
  },
  list: {
    display: "flex",
    flexDirection: "column" as const,
    gap: 4,
    maxHeight: 220,
    overflowY: "auto" as const,
  },
  item: {
    border: "1px solid transparent",
    borderRadius: 12,
    padding: "10px 12px",
    background: "transparent",
    color: "#1e1b1a",
    fontSize: "0.84rem",
    textAlign: "left" as const,
    cursor: "pointer",
    fontFamily: "inherit",
  },
  itemActive: {
    background: "rgba(227, 0, 15, 0.08)",
    border: "1px solid rgba(227, 0, 15, 0.14)",
    color: "#b0000d",
    fontWeight: 700,
  },
  empty: {
    margin: 0,
    padding: "10px 6px",
    color: "#8d8681",
    fontSize: "0.8rem",
  },
  helper: {
    margin: "8px 2px 0",
    color: "#8d8681",
    fontSize: "0.74rem",
  },
} as const;

export default function BranchSelector({
  branches,
  allBranchCount,
  branchFilter,
  containerRef,
  loading,
  open,
  selectedBranch,
  showSearch,
  onFilterChange,
  onSelect,
  onToggle,
}: {
  branches: string[];
  allBranchCount: number;
  branchFilter: string;
  containerRef: RefObject<HTMLDivElement>;
  loading: boolean;
  open: boolean;
  selectedBranch: string;
  showSearch: boolean;
  onFilterChange: (value: string) => void;
  onSelect: (branch: string) => void;
  onToggle: () => void;
}) {
  return (
    <div style={branchStyles.wrapper} ref={containerRef}>
      <div style={branchStyles.header}>
        <span style={branchStyles.label}>Active branch</span>
        {allBranchCount > 1 ? <span style={branchStyles.counter}>{allBranchCount} available</span> : null}
      </div>
      <div style={branchStyles.anchor}>
        <button
          onClick={onToggle}
          disabled={loading}
          style={branchStyles.trigger}
        >
          <span style={branchStyles.triggerText}>{selectedBranch}</span>
          <span style={branchStyles.triggerMeta}>{loading ? "Updating..." : "Switch"}</span>
        </button>
        {open && (
          <div style={branchStyles.menu}>
            {showSearch && (
              <input
                value={branchFilter}
                onChange={(event) => onFilterChange(event.target.value)}
                placeholder="Search branch"
                style={branchStyles.search}
              />
            )}
            <div style={branchStyles.list}>
              {branches.length > 0 ? branches.map((branch) => (
                <button
                  key={branch}
                  onClick={() => onSelect(branch)}
                  style={{
                    ...branchStyles.item,
                    ...(branch === selectedBranch ? branchStyles.itemActive : {}),
                  }}
                >
                  {branch}
                </button>
              )) : (
                <p style={branchStyles.empty}>No matching branches.</p>
              )}
            </div>
            {allBranchCount > 5 && (
              <p style={branchStyles.helper}>Scroll to browse all branches</p>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
