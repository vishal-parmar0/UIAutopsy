"use client";

import { useEffect } from "react";
import type { HistoryEntry } from "../../lib/types";
import { IconClose } from "../Icons";
import styles from "./workspace.module.css";

interface HistoryDrawerProps {
  entries: HistoryEntry[];
  onOpen: (entry: HistoryEntry) => void;
  onDelete: (id: string) => void;
  onClearAll: () => void;
  onClose: () => void;
}

export function HistoryDrawer({
  entries,
  onOpen,
  onDelete,
  onClearAll,
  onClose,
}: HistoryDrawerProps) {
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [onClose]);

  return (
    <aside className={styles.drawer} aria-label="Session history">
      <div className={styles.panelHead}>
        <h2 className={styles.panelTitle}>History ({entries.length}/15)</h2>
        <button
          type="button"
          className={`${styles.btn} ${styles.btnSmall}`}
          onClick={onClose}
          aria-label="Close history drawer"
        >
          <IconClose size={14} />
        </button>
      </div>

      <div className={styles.panelBody}>
        <p className={styles.hint}>
          Stored locally in <code>uiautopsy_history_v1</code> (1-hour TTL, credentials stripped).
        </p>

        {entries.length > 0 && (
          <button type="button" className={styles.btn} onClick={onClearAll}>
            Clear all history
          </button>
        )}

        {entries.length === 0 ? (
          <div className={styles.subBox}>
            <p className={styles.hint}>No recent audit snapshots saved in this session.</p>
          </div>
        ) : (
          entries.map((entry) => (
            <div key={entry.id} className={styles.historyItem}>
              <div className={styles.rowBetween}>
                <strong style={{ fontSize: 12, wordBreak: "break-all" }}>
                  {entry.pageTitle || entry.url}
                </strong>
                <button
                  type="button"
                  className={`${styles.btn} ${styles.btnSmall}`}
                  onClick={() => onDelete(entry.id)}
                  aria-label={`Delete history entry for ${entry.url}`}
                >
                  ×
                </button>
              </div>
              <p className={styles.hint}>{entry.summary}</p>
              <p className={styles.hint}>
                {new Date(entry.savedAt).toLocaleTimeString()} · {entry.totals.works}W /{" "}
                {entry.totals.broken}B / {entry.totals.unclear}U
              </p>
              <button
                type="button"
                className={`${styles.btn} ${styles.btnSmall} ${styles.btnAmber}`}
                onClick={() => onOpen(entry)}
              >
                Open snapshot
              </button>
            </div>
          ))
        )}
      </div>
    </aside>
  );
}
