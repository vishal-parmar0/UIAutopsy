"use client";

import { useEffect } from "react";
import {
  ALLOWED_GEMMA_MODELS,
  type AuthMode,
  type GemmaModelId,
  type HealthResponse,
} from "../../lib/types";
import { IconClose } from "../Icons";
import { ThemeToggle } from "../ThemeToggle";
import styles from "./workspace.module.css";

interface SettingsDrawerProps {
  authMode: AuthMode;
  hasAuth: boolean;
  selectedModel: GemmaModelId;
  health: HealthResponse | null;
  onModelChange: (model: GemmaModelId) => void;
  onOpenAccess: () => void;
  onClearSession: () => void;
  onClose: () => void;
}

export function SettingsDrawer({
  authMode,
  hasAuth,
  selectedModel,
  health,
  onModelChange,
  onOpenAccess,
  onClearSession,
  onClose,
}: SettingsDrawerProps) {
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [onClose]);

  return (
    <aside className={styles.drawer} aria-label="Workspace settings">
      <div className={styles.panelHead}>
        <h2 className={styles.panelTitle}>Settings</h2>
        <button
          type="button"
          className={`${styles.btn} ${styles.btnSmall}`}
          onClick={onClose}
          aria-label="Close settings drawer"
        >
          <IconClose size={14} />
        </button>
      </div>

      <div className={styles.panelBody}>
        <div className={styles.subBox}>
          <div className={styles.subBoxTitle}>Theme</div>
          <ThemeToggle className={styles.btn} />
        </div>

        <div className={styles.subBox}>
          <div className={styles.subBoxTitle}>Gemma 4 Model (Allowlist Only)</div>
          <select
            className={styles.select}
            value={selectedModel}
            onChange={(e) => onModelChange(e.target.value as GemmaModelId)}
            aria-label="Select Gemma 4 model"
          >
            {ALLOWED_GEMMA_MODELS.map((m) => (
              <option key={m} value={m}>
                {m}
              </option>
            ))}
          </select>
          <p className={styles.hint}>
            UIAutopsy strictly restricts AI calls to Google Gemma 4 models only.
          </p>
        </div>

        <div className={styles.subBox}>
          <div className={styles.subBoxTitle}>Session Authentication</div>
          <p className={styles.hint}>
            Status: <strong>{hasAuth ? `${authMode === "code" ? "Access code" : "BYOK Gemma key"} loaded (RAM)` : "Not configured"}</strong>
          </p>
          <div className={styles.row}>
            <button type="button" className={`${styles.btn} ${styles.btnAmber}`} onClick={onOpenAccess}>
              {hasAuth ? "Update credentials" : "Enter credentials"}
            </button>
            <button type="button" className={styles.btn} onClick={onClearSession}>
              Clear session
            </button>
          </div>
        </div>

        {health && (
          <div className={styles.subBox}>
            <div className={styles.subBoxTitle}>Backend Runtime Status</div>
            <p className={styles.hint}>Browser ready: {String(health.browser_ready)}</p>
            <p className={styles.hint}>Server model: {health.gemma_model}</p>
            <p className={styles.hint}>Server Gemma key configured: {String(health.gemma_configured)}</p>
            <p className={styles.hint}>Shared code enabled: {String(health.code_enabled)}</p>
            <p className={styles.hint}>Allow local targets: {String(health.allow_local)}</p>
          </div>
        )}
      </div>
    </aside>
  );
}
