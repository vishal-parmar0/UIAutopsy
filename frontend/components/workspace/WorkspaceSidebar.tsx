"use client";

import styles from "./workspace.module.css";

export type SidebarTab = "canvas" | "new" | "results" | "history" | "settings";

interface WorkspaceSidebarProps {
  active: SidebarTab;
  historyCount: number;
  onSelect: (tab: SidebarTab) => void;
}

const ITEMS: { key: SidebarTab; label: string; icon: React.ReactNode }[] = [
  {
    key: "canvas",
    label: "Canvas view",
    icon: (
      <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2">
        <rect x="3" y="3" width="7" height="7" />
        <rect x="14" y="3" width="7" height="7" />
        <rect x="3" y="14" width="7" height="7" />
        <rect x="14" y="14" width="7" height="7" />
      </svg>
    ),
  },
  {
    key: "new",
    label: "New audit setup",
    icon: (
      <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2">
        <path d="M12 5v14M5 12h14" />
      </svg>
    ),
  },
  {
    key: "results",
    label: "Results & fixes",
    icon: (
      <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2">
        <path d="M9 11l3 3 8-8" />
        <path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11" />
      </svg>
    ),
  },
  {
    key: "history",
    label: "Session history",
    icon: (
      <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2">
        <circle cx="12" cy="12" r="9" />
        <path d="M12 7v5l3 2" />
      </svg>
    ),
  },
  {
    key: "settings",
    label: "Settings & model",
    icon: (
      <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2">
        <circle cx="12" cy="12" r="3" />
        <path d="M12 2v3M12 19v3M4.9 4.9l2.1 2.1M17 17l2.1 2.1M2 12h3M19 12h3M4.9 19.1 7 17M17 7l2.1-2.1" />
      </svg>
    ),
  },
];

export function WorkspaceSidebar({ active, historyCount, onSelect }: WorkspaceSidebarProps) {
  return (
    <nav className={styles.sidebar} aria-label="Workspace navigation">
      {ITEMS.map((item) => (
        <button
          key={item.key}
          type="button"
          className={`${styles.sideBtn} ${active === item.key ? styles.sideBtnActive : ""}`}
          onClick={() => onSelect(item.key)}
          title={item.label}
          aria-label={item.label}
          aria-pressed={active === item.key}
        >
          {item.icon}
          {item.key === "history" && historyCount > 0 && (
            <span className={styles.sideBadge}>{historyCount > 9 ? "9+" : historyCount}</span>
          )}
        </button>
      ))}
    </nav>
  );
}
