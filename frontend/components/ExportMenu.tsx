"use client";

import { useEffect, useRef, useState } from "react";
import {
  buildFixPromptFromAudit,
  buildHtmlExport,
  buildJsonExport,
  triggerFileDownload,
} from "../lib/ReportExport";
import type { Audit, ScanResponse } from "../lib/types";
import { IconCopy } from "./Icons";
import styles from "./workspace/workspace.module.css";

interface ExportMenuProps {
  audit: Audit | null;
  scan: ScanResponse | null;
  disabled?: boolean;
}

export function ExportMenu({ audit, scan, disabled }: ExportMenuProps) {
  const [open, setOpen] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);
  const wrapRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!open) return;
    const onDocClick = (e: MouseEvent) => {
      if (wrapRef.current && !wrapRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setOpen(false);
    };
    document.addEventListener("mousedown", onDocClick);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onDocClick);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  const slug = (audit?.id ?? "report").slice(0, 8);

  const handleJson = () => {
    if (!audit) return;
    const payload = buildJsonExport(audit, scan);
    triggerFileDownload(
      `uiautopsy-${slug}.json`,
      JSON.stringify(payload, null, 2),
      "application/json"
    );
    setOpen(false);
  };

  const handleHtml = () => {
    if (!audit) return;
    const html = buildHtmlExport(audit);
    triggerFileDownload(`uiautopsy-${slug}.html`, html, "text/html;charset=utf-8");
    setOpen(false);
  };

  const handleCopyPrompt = async () => {
    if (!audit) return;
    const text = buildFixPromptFromAudit(audit);
    try {
      await navigator.clipboard.writeText(text);
    } catch {
      const ta = document.createElement("textarea");
      ta.value = text;
      document.body.appendChild(ta);
      ta.select();
      document.execCommand("copy");
      document.body.removeChild(ta);
    }
    setFeedback("Copied!");
    window.setTimeout(() => {
      setFeedback(null);
      setOpen(false);
    }, 900);
  };

  return (
    <div ref={wrapRef} className={styles.exportWrap}>
      <button
        type="button"
        className={`${styles.btn} ${styles.btnAmber}`}
        disabled={disabled || !audit}
        onClick={() => setOpen((v) => !v)}
        aria-expanded={open}
        aria-haspopup="menu"
      >
        Export ▾
      </button>
      {open && audit && (
        <div className={styles.exportDropdown} role="menu">
          <button type="button" className={styles.exportItem} role="menuitem" onClick={handleJson}>
            Download JSON report
          </button>
          <button type="button" className={styles.exportItem} role="menuitem" onClick={handleHtml}>
            Download HTML report (text-only)
          </button>
          <button
            type="button"
            className={styles.exportItem}
            role="menuitem"
            onClick={() => void handleCopyPrompt()}
          >
            <IconCopy size={13} /> {feedback ?? "Copy fix prompt"}
          </button>
        </div>
      )}
    </div>
  );
}
