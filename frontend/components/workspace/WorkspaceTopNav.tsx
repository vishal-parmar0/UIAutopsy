"use client";

import Link from "next/link";
import type { Audit, ScanResponse } from "../../lib/types";
import { ExportMenu } from "../ExportMenu";
import { BrandMark } from "../Icons";
import { LoadingDots } from "../LoadingDots";
import { ThemeToggle } from "../ThemeToggle";
import styles from "./workspace.module.css";

interface WorkspaceTopNavProps {
  targetUrl: string;
  onUrlChange: (value: string) => void;
  onUrlEnter: () => void;
  statusLabel: string;
  statusKind: "idle" | "running" | "done" | "error";
  audit: Audit | null;
  scan: ScanResponse | null;
  onDoneClick?: () => void;
}

export function WorkspaceTopNav({
  targetUrl,
  onUrlChange,
  onUrlEnter,
  statusLabel,
  statusKind,
  audit,
  scan,
  onDoneClick,
}: WorkspaceTopNavProps) {
  const pillClass =
    statusKind === "running"
      ? `${styles.statusPill} ${styles.statusRunning}`
      : statusKind === "done"
        ? `${styles.statusPill} ${styles.statusDone}`
        : statusKind === "error"
          ? `${styles.statusPill} ${styles.statusError}`
          : styles.statusPill;

  return (
    <header className={styles.topNav}>
      <div className={styles.topBrandGroup}>
        <Link href="/" className={styles.brandLink}>
          <BrandMark size={22} />
          <span>UIAutopsy</span>
        </Link>
        <Link href="/sample" className={`${styles.btn} ${styles.btnSmall}`}>
          Sample
        </Link>
      </div>

      <div className={styles.urlBarWrap}>
        <input
          className={styles.urlInput}
          type="url"
          aria-label="Target website URL"
          placeholder="https://example.com"
          value={targetUrl}
          onChange={(e) => onUrlChange(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter") onUrlEnter();
          }}
        />
      </div>

      <div className={styles.topRight}>
        {statusKind === "done" && onDoneClick ? (
          <button
            type="button"
            className={pillClass}
            onClick={onDoneClick}
            title="Start a new audit"
          >
            {statusLabel}
          </button>
        ) : (
          <span className={pillClass} role="status" aria-live="polite">
            {statusLabel}
            {statusKind === "running" && <LoadingDots />}
          </span>
        )}
        <ExportMenu audit={audit} scan={scan} disabled={!audit} />
        <ThemeToggle className={`${styles.btn} ${styles.btnSmall}`} compact />
      </div>
    </header>
  );
}
