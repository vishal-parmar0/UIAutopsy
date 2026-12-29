"use client";

import Link from "next/link";
import { useState } from "react";
import { ApiError, generateFixes, shouldShowSampleLink } from "../../lib/api";
import type { Audit, AuthCredentials, FixMode, FixResponse } from "../../lib/types";
import { IconCopy } from "../Icons";
import { LoadingDots } from "../LoadingDots";
import styles from "./workspace.module.css";

interface FixTabProps {
  audit: Audit | null;
  controlId: number | null;
  mode: FixMode;
  auth: AuthCredentials;
  defaultExplanation?: string;
  defaultSuggestedFix?: string;
  defaultGuidance?: string;
  onAuthError?: (msg: string) => void;
}

export function FixTab({
  audit,
  controlId,
  mode: initialMode,
  auth,
  defaultExplanation,
  defaultSuggestedFix,
  defaultGuidance,
  onAuthError,
}: FixTabProps) {
  const [mode, setMode] = useState<FixMode>(initialMode);
  const [note, setNote] = useState("");
  const [codeFiles, setCodeFiles] = useState<File[]>([]);
  const [loading, setLoading] = useState(false);
  const [fixData, setFixData] = useState<FixResponse | null>(null);
  const [error, setError] = useState<ApiError | Error | null>(null);
  const [copiedKey, setCopiedKey] = useState<string | null>(null);

  const copyText = async (key: string, text: string) => {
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
    setCopiedKey(key);
    window.setTimeout(() => setCopiedKey(null), 1400);
  };

  const handleGenerate = async () => {
    setError(null);
    setLoading(true);
    try {
      const resp = await generateFixes({
        mode,
        auditId: audit?.id ?? null,
        controlIds: mode === "single" && controlId != null ? [controlId] : [],
        note: note.trim(),
        codeFiles,
        auth,
      });
      setFixData(resp);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401 && onAuthError) {
        onAuthError(err.message);
      }
      setError(err instanceof Error ? err : new Error("Could not generate fix plan."));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={{ display: "grid", gap: 10 }}>
      {(defaultExplanation || defaultSuggestedFix) && (
        <div className={styles.subBox}>
          <div className={styles.subBoxTitle}>Latest Audit AI Assessment (Gemma 4)</div>
          {defaultExplanation && <p style={{ fontSize: 12 }}>{defaultExplanation}</p>}
          {defaultSuggestedFix && (
            <p className={styles.hint}>
              <strong>Suggested fix:</strong> {defaultSuggestedFix}
            </p>
          )}
          {defaultGuidance && (
            <p className={styles.hint}>
              <strong>Guidance:</strong> {defaultGuidance}
            </p>
          )}
        </div>
      )}

      <div className={styles.subBox}>
        <div className={styles.subBoxTitle}>Generate Deeper Fix Plan (POST /fixes)</div>
        <div className={styles.row}>
          {(["single", "all_broken", "general"] as FixMode[]).map((m) => (
            <button
              key={m}
              type="button"
              className={`${styles.pill} ${mode === m ? styles.pillActive : ""}`}
              onClick={() => setMode(m)}
            >
              {m === "all_broken" ? "All broken" : m}
            </button>
          ))}
        </div>

        <label className={styles.field}>
          <span className={styles.fieldLabel}>Developer note (optional)</span>
          <textarea
            className={styles.textarea}
            placeholder="Describe framework, component name, or symptoms..."
            maxLength={2000}
            value={note}
            onChange={(e) => setNote(e.target.value)}
          />
        </label>

        <label className={styles.field}>
          <span className={styles.fieldLabel}>Attach source code (optional, max 3, ≤ 100 KB)</span>
          <input
            className={styles.input}
            type="file"
            multiple
            accept=".html,.htm,.css,.scss,.js,.jsx,.mjs,.cjs,.ts,.tsx,.json,.py,.vue,.svelte,.md,.txt"
            onChange={(e) => {
              const picked = Array.from(e.target.files ?? []).slice(0, 3);
              setCodeFiles(picked.filter((f) => f.size <= 100 * 1024));
              e.target.value = "";
            }}
          />
        </label>
        {codeFiles.length > 0 && (
          <div className={styles.chipRow}>
            {codeFiles.map((f, idx) => (
              <span key={`${f.name}-${idx}`} className={styles.chip}>
                {f.name}
                <button
                  type="button"
                  onClick={() => setCodeFiles((p) => p.filter((_, i) => i !== idx))}
                  style={{ border: "none", background: "transparent", cursor: "pointer" }}
                >
                  ×
                </button>
              </span>
            ))}
          </div>
        )}
        {codeFiles.length === 0 && (
          <p className={styles.hint}>
            No source code attached — root-cause explanations will be marked as guesses.
          </p>
        )}

        <button
          type="button"
          className={`${styles.btn} ${styles.btnAmber}`}
          disabled={loading}
          onClick={() => void handleGenerate()}
        >
          {loading ? (
            <>
              Asking Gemma 4 <LoadingDots />
            </>
          ) : (
            "Generate fix suggestion"
          )}
        </button>

        {error && (
          <div className={styles.errBox} role="alert">
            {error.message}{" "}
            {shouldShowSampleLink(error) && (
              <Link href="/sample" style={{ textDecoration: "underline" }}>
                View sample →
              </Link>
            )}
          </div>
        )}
      </div>

      {fixData && (
        <div className={styles.subBox}>
          <div className={styles.rowBetween}>
            <span className={styles.subBoxTitle}>Gemma 4 Fix Plan ({fixData.model})</span>
            {fixData.cause_is_guess && (
              <span className={`${styles.badge} ${styles.badgeRisky}`}>Guess (no code proof)</span>
            )}
          </div>
          <p style={{ fontSize: 12 }}>
            <strong>Likely cause:</strong> {fixData.likely_cause}
          </p>
          <p style={{ fontSize: 12 }}>
            <strong>Suggested change:</strong> {fixData.suggested_change}
          </p>

          {fixData.grouped_issues.length > 0 && (
            <div style={{ display: "grid", gap: 6 }}>
              <span className={styles.fieldLabel}>Grouped issues</span>
              {fixData.grouped_issues.map((g, i) => (
                <div key={i} className={styles.subBox}>
                  <strong style={{ fontSize: 11 }}>
                    {g.group_title} ({g.control_ids.map((id) => `#${id}`).join(", ")})
                  </strong>
                  <p className={styles.hint}>{g.summary}</p>
                </div>
              ))}
            </div>
          )}

          <div className={styles.row}>
            <button
              type="button"
              className={`${styles.btn} ${styles.btnSmall} ${styles.btnAmber}`}
              onClick={() => void copyText("prompt", fixData.copy_prompt)}
            >
              <IconCopy size={12} /> {copiedKey === "prompt" ? "Copied prompt!" : "Copy fix prompt"}
            </button>
            <button
              type="button"
              className={`${styles.btn} ${styles.btnSmall}`}
              onClick={() => void copyText("fix", fixData.suggested_change)}
            >
              <IconCopy size={12} /> {copiedKey === "fix" ? "Copied!" : "Copy suggestion"}
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
