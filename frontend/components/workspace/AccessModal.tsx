"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import type { AuthMode } from "../../lib/types";
import { IconClose } from "../Icons";
import styles from "./workspace.module.css";

interface AccessModalProps {
  initialMode: AuthMode;
  errorMsg?: string | null;
  noticeMsg?: string | null;
  confirmLabel?: string;
  onConfirm: (mode: AuthMode, value: string) => void;
  onClose: () => void;
}

export function AccessModal({
  initialMode,
  errorMsg,
  noticeMsg,
  confirmLabel = "Save credentials (RAM only)",
  onConfirm,
  onClose,
}: AccessModalProps) {
  const [mode, setMode] = useState<AuthMode>(initialMode);
  const [value, setValue] = useState("");
  const [localError, setLocalError] = useState<string | null>(null);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [onClose]);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = value.trim();
    if (!trimmed) {
      setLocalError(
        mode === "code" ? "Enter an access code." : "Enter your Gemma 4 API key."
      );
      return;
    }
    if (mode === "user_key" && (trimmed.length < 10 || /\s/.test(trimmed))) {
      setLocalError("Gemma API key must be at least 10 characters with no whitespace.");
      return;
    }
    setLocalError(null);
    onConfirm(mode, trimmed);
  };

  return (
    <div className={styles.backdrop} role="dialog" aria-modal="true" aria-label="Authentication">
      <div className={styles.modal} onClick={(e) => e.stopPropagation()}>
        <div className={styles.nodeHeadCoral}>
          <span>Access Credentials</span>
          <button
            type="button"
            className={`${styles.btn} ${styles.btnSmall}`}
            onClick={onClose}
            aria-label="Close access modal"
          >
            <IconClose size={13} />
          </button>
        </div>

        <form className={styles.nodeBody} onSubmit={handleSubmit}>
          {noticeMsg && <div className={styles.warnBox}>{noticeMsg}</div>}
          {(localError || errorMsg) && (
            <div className={styles.errBox} role="alert">
              {localError || errorMsg}{" "}
              <Link href="/sample" style={{ textDecoration: "underline", fontWeight: 700 }}>
                View offline sample report →
              </Link>
            </div>
          )}

          <div className={styles.row}>
            <button
              type="button"
              className={`${styles.pill} ${mode === "code" ? styles.pillActive : ""}`}
              onClick={() => {
                setMode("code");
                setLocalError(null);
              }}
            >
              Shared Access Code
            </button>
            <button
              type="button"
              className={`${styles.pill} ${mode === "user_key" ? styles.pillActive : ""}`}
              onClick={() => {
                setMode("user_key");
                setLocalError(null);
              }}
            >
              Own Gemma 4 Key (BYOK)
            </button>
          </div>

          <label className={styles.field}>
            <span className={styles.fieldLabel}>
              {mode === "code" ? "Access Code" : "Google AI Studio Gemma 4 API Key"}
            </span>
            <input
              className={styles.input}
              type="password"
              autoComplete="off"
              autoFocus
              value={value}
              onChange={(e) => setValue(e.target.value)}
              placeholder={mode === "code" ? "Enter access code" : "AIza..."}
            />
          </label>

          <p className={styles.hint}>
            Held strictly in React memory only. Never saved to localStorage, cookies, or logs.
          </p>

          <div className={styles.rowBetween}>
            <button type="button" className={styles.btn} onClick={onClose}>
              Cancel
            </button>
            <button type="submit" className={`${styles.btn} ${styles.btnAmber}`}>
              {confirmLabel}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
