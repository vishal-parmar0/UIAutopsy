"use client";

import Link from "next/link";
import { BrandMark, IconDownload } from "@/components/Icons";
import { LoadingDots } from "@/components/LoadingDots";
import { ThemeToggle } from "@/components/ThemeToggle";
import styles from "./workspace.module.css";

interface WorkspaceTopNavProps {
  targetUrl: string;
  onUrlChange: (value: string) => void;
  onUrlEnter: () => void;
  statusLabel: string;
  statusKind: "ready" | "running" | "done" | "error";
  canExport: boolean;
  onExport: () => void;
  onDoneClick?: () => void;
}

export function WorkspaceTopNav({
  targetUrl,
  onUrlChange,
  onUrlEnter,
  statusLabel,
  statusKind,
  canExport,
  onExport,
  onDoneClick,
}: WorkspaceTopNavProps) {
  const statusClass =
    statusKind === "running"
      ? styles.statusRunning
      : statusKind === "done"
      ? styles.statusDone
      : statusKind === "error"
      ? styles.statusError
      : styles.statusReady;

  return (
    <header className={styles.topNav}>
      <div className={styles.topLeft}>
        <Link href="/" className={styles.brandBtn} aria-label="UIAutopsy home">
          <BrandMark variant="dark" size={22} />
          <span className={styles.brandName}>UIAUTOPSY</span>
        </Link>
        <span className={styles.sep} aria-hidden="true">/</span>
        <input
          type="url"
          className={styles.urlInput}
          value={targetUrl}
          onChange={(e) => onUrlChange(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter") {
              e.preventDefault();
              onUrlEnter();
            }
          }}
          placeholder="Paste app URL (https://...)"
          aria-label="Target app URL"
          title="Paste or edit the target app URL"
        />
        {statusKind === "done" && onDoneClick ? (
          <button
            type="button"
            className={`${styles.statusPill} ${statusClass} ${styles.statusBtn}`}
            onClick={onDoneClick}
            title="Done — click to return to the New Audit page"
            aria-label="Done — return to New Audit page"
          >
            {statusLabel}
          </button>
        ) : statusKind !== "ready" ? (
          <span className={`${styles.statusPill} ${statusClass}`} role="status">
            {statusKind === "running" ? (
              <>
                {statusLabel.replace(/\.{3}$/, "")}
                <LoadingDots />
              </>
            ) : (
              statusLabel
            )}
          </span>
        ) : null}
      </div>

      <div className={styles.topRight}>
        {canExport && (
          <button
            type="button"
            className={`${styles.navBtn} ${styles.navBtnAmber}`}
            onClick={onExport}
            aria-label="Export report"
            title="Export report"
          >
            <IconDownload size={13} />
            <span className={styles.navBtnText}>Export</span>
          </button>
        )}
        <ThemeToggle className={styles.navBtn} />
      </div>
    </header>
  );
}
