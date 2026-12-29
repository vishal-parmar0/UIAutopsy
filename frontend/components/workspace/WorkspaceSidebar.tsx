"use client";

import {
  IconCanvas,
  IconFactCheck,
  IconHistory,
  IconPlus,
  IconSettings,
} from "@/components/Icons";
import styles from "./workspace.module.css";

export type SidebarTab = "canvas" | "new" | "results" | "history" | "settings";

interface WorkspaceSidebarProps {
  active: SidebarTab;
  historyCount?: number;
  onSelect: (tab: SidebarTab) => void;
}

const ITEMS: { key: SidebarTab; label: string; icon: React.ReactNode }[] = [
  { key: "canvas", label: "Canvas", icon: <IconCanvas size={18} /> },
  { key: "new", label: "New audit", icon: <IconPlus size={18} /> },
  { key: "results", label: "Results", icon: <IconFactCheck size={18} /> },
  { key: "history", label: "Session history", icon: <IconHistory size={18} /> },
  { key: "settings", label: "Settings", icon: <IconSettings size={18} /> },
];

export function WorkspaceSidebar({ active, historyCount = 0, onSelect }: WorkspaceSidebarProps) {
  return (
    <aside className={styles.sidebar} aria-label="Workspace navigation">
      {ITEMS.map((item, idx) => (
        <div key={item.key} className={styles.sideItemWrap} style={idx === 4 ? { marginTop: 6 } : undefined}>
          <button
            type="button"
            aria-label={item.key === "history" && historyCount > 0 ? `Session history (${historyCount})` : item.label}
            aria-pressed={active === item.key}
            onClick={() => onSelect(item.key)}
            className={`${styles.sideBtn} ${active === item.key ? styles.sideBtnActive : ""}`}
          >
            {item.icon}
            {item.key === "history" && historyCount > 0 && (
              <span className={styles.sideBadge} aria-hidden="true">
                {historyCount > 9 ? "9+" : historyCount}
              </span>
            )}
          </button>
          <span className={styles.tooltip} role="tooltip">
            {item.key === "history" && historyCount > 0 ? `${item.label} (${historyCount})` : item.label}
          </span>
        </div>
      ))}
    </aside>
  );
}
