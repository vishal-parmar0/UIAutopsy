"use client";

import Link from "next/link";
import { useState } from "react";
import { IconClose, IconInfo, IconShield } from "@/components/Icons";
import type { AuthCredentials } from "@/lib/types";
import styles from "./workspace.module.css";

interface AccessModalProps {
  initialMode: "code" | "user_key";
  errorMsg?: string | null;
  noticeMsg?: string | null;
  onConfirm: (auth: AuthCredentials) => void;
  onClose: () => void;
  confirmLabel?: string;
}

export function AccessModal({
  initialMode,
  errorMsg,
  noticeMsg,
  onConfirm,
  onClose,
  confirmLabel = "Continue & Scan",
}: AccessModalProps) {
  const [mode, setMode] = useState<"code" | "user_key">(initialMode);
  const [value, setValue] = useState("");
  const [localError, setLocalError] = useState<string | null>(null);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = value.trim();
    if (!trimmed) {
      setLocalError(
        mode === "code"
          ? "Enter your access code to continue."
          : "Paste your Gemma API key to continue."
      );
      return;
    }
    if (mode === "user_key" && (trimmed.length < 10 || /\s/.test(trimmed))) {
      setLocalError("That does not look like a valid API key.");
      return;
    }
    setLocalError(null);
    onConfirm({ mode, value: trimmed });
  };

  return (
    <div className={styles.modalBackdrop} role="dialog" aria-modal="true" aria-label="Choose how to run your scan">
      <div className={styles.accessModalCard}>
        <div className={styles.drawerHead}>
          <span className={styles.drawerTitle}>CHOOSE ACCESS</span>
          <button type="button" className={styles.drawerClose} onClick={onClose} aria-label="Close access dialog">
            <IconClose size={16} />
          </button>
        </div>

        <form className={styles.accessModalBody} onSubmit={handleSubmit}>
          <p className={styles.detailText}>
            Pick how to power Gemma 4 for this scan. Your choice stays in memory for this tab only and is never saved to browser storage.
          </p>

          <div className={styles.choiceGrid} role="radiogroup" aria-label="Access method">
            <button
              type="button"
              role="radio"
              aria-checked={mode === "code"}
              className={`${styles.choiceBtn} ${mode === "code" ? styles.choiceBtnActive : ""}`}
              onClick={() => {
                setMode("code");
                setValue("");
                setLocalError(null);
              }}
            >
              <strong>I have an access code</strong>
              <span>Use the shared access code provided by the host</span>
            </button>

            <button
              type="button"
              role="radio"
              aria-checked={mode === "user_key"}
              className={`${styles.choiceBtn} ${mode === "user_key" ? styles.choiceBtnActive : ""}`}
              onClick={() => {
                setMode("user_key");
                setValue("");
                setLocalError(null);
              }}
            >
              <strong>Use my own Gemma API key</strong>
              <span>Used only for your run · never falls back to host key</span>
            </button>
          </div>

          <label className={styles.miniField}>
            <span>{mode === "code" ? "Access code" : "Your Gemma API key (from Google AI Studio)"}</span>
            <input
              type="password"
              className={styles.miniInput}
              value={value}
              onChange={(e) => {
                setValue(e.target.value);
                setLocalError(null);
              }}
              placeholder={mode === "code" ? "Enter access code" : "AIza..."}
              autoComplete="off"
              autoFocus
            />
          </label>

          {mode === "user_key" && (
            <div className={styles.miniNotice}>
              <IconShield size={13} />
              <span>
                Sent over HTTPS (or localhost in dev), used only for your audit, and never stored, logged, or returned. If your key fails, UIAutopsy stops cleanly instead of using the host key.
              </span>
            </div>
          )}

          {noticeMsg && (
            <div className={styles.miniNotice} role="status" style={{ borderColor: "var(--amber)", background: "var(--amber-tint)" }}>
              <IconInfo size={13} />
              <span>{noticeMsg}</span>
            </div>
          )}

          {(localError || errorMsg) && (
            <div className={styles.miniError} role="alert" style={{ display: "flex", flexDirection: "column", gap: 6 }}>
              <span>{localError || errorMsg}</span>
              <Link href="/sample" className={styles.sampleInlineLink}>
                View sample report →
              </Link>
            </div>
          )}

          <div className={styles.accessModalFoot}>
            <Link href="/sample" className={styles.sampleInlineLink}>
              <IconInfo size={13} />
              View sample report
            </Link>
            <button type="submit" className={styles.scanPrimaryBtn}>
              {confirmLabel}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
