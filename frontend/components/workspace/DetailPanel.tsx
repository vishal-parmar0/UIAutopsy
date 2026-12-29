"use client";

import { useEffect, useState } from "react";
import type {
  Audit,
  AuditResult,
  AuthCredentials,
  Control,
  MissingItem,
  Plan,
  SetupStep,
} from "../../lib/types";
import { AuthImage } from "../AuthImage";
import { IconClose } from "../Icons";
import { VerdictPill } from "./ControlCardNode";
import { FixTab } from "./FixTab";
import styles from "./workspace.module.css";

export type DetailTab = "overview" | "evidence" | "steps" | "fix";
export type DetailMode = "control" | "missing" | "all_fix";

interface DetailPanelProps {
  mode: DetailMode;
  control?: Control;
  allControls: Control[];
  plan?: Plan;
  result?: AuditResult;
  missingItem?: MissingItem;
  audit: Audit | null;
  auth: AuthCredentials;
  activeTab: DetailTab;
  draftPurpose: string;
  draftExpected: string;
  draftSteps: SetupStep[];
  canRetest: boolean;
  retesting: boolean;
  onTabChange: (tab: DetailTab) => void;
  onSaveOverrides: (purpose: string, expected: string, steps: SetupStep[]) => void;
  onResetOverrides: () => void;
  onRetest: (purpose: string, expected: string, steps: SetupStep[]) => void;
  onLightbox: (src: string, alt: string) => void;
  onClose: () => void;
  onAuthError?: (msg: string) => void;
}

export function DetailPanel({
  mode,
  control,
  allControls,
  plan,
  result,
  missingItem,
  audit,
  auth,
  activeTab,
  draftPurpose,
  draftExpected,
  draftSteps,
  canRetest,
  retesting,
  onTabChange,
  onSaveOverrides,
  onResetOverrides,
  onRetest,
  onLightbox,
  onClose,
  onAuthError,
}: DetailPanelProps) {
  const [purpose, setPurpose] = useState(draftPurpose);
  const [expected, setExpected] = useState(draftExpected);
  const [steps, setSteps] = useState<SetupStep[]>(draftSteps);
  const [savedFlag, setSavedFlag] = useState(false);

  useEffect(() => {
    setPurpose(draftPurpose);
    setExpected(draftExpected);
    setSteps(draftSteps);
  }, [control?.id, draftPurpose, draftExpected, draftSteps]);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [onClose]);

  const addStep = () => {
    if (steps.length >= 6 || allControls.length === 0) return;
    setSteps((prev) => [...prev, { kind: "click", control_id: allControls[0].id, text: "" }]);
  };

  const ai = result?.ai_assessment;

  return (
    <aside className={styles.detailPanel} role="dialog" aria-label="Control inspector">
      <div className={styles.panelHead}>
        <div>
          <h2 className={styles.panelTitle}>
            {mode === "missing"
              ? missingItem?.name ?? "Missing control"
              : mode === "all_fix"
                ? "All Broken Fix Plan"
                : control
                  ? `#${String(control.id).padStart(2, "0")} ${control.name}`
                  : "Inspector"}
          </h2>
          <p className={styles.hint}>
            {mode === "control" && control
              ? `${control.role} · tag <${control.tag}> · ${control.locator}`
              : mode === "missing"
                ? "Reported in design reference, missing in live DOM"
                : "Generate grouped Gemma 4 fixes across broken controls"}
          </p>
        </div>
        <button
          type="button"
          className={`${styles.btn} ${styles.btnSmall}`}
          onClick={onClose}
          aria-label="Close detail panel"
        >
          <IconClose size={14} />
        </button>
      </div>

      {mode === "control" ? (
        <div className={styles.tabBar} role="tablist">
          {(["overview", "evidence", "steps", "fix"] as DetailTab[]).map((t) => (
            <button
              key={t}
              type="button"
              role="tab"
              aria-selected={activeTab === t}
              className={`${styles.tabBtn} ${activeTab === t ? styles.tabBtnActive : ""}`}
              onClick={() => onTabChange(t)}
            >
              {t}
            </button>
          ))}
        </div>
      ) : (
        <div className={styles.tabBar} style={{ gridTemplateColumns: "1fr" }}>
          <div className={`${styles.tabBtn} ${styles.tabBtnActive}`} style={{ textAlign: "center" }}>
            {mode === "missing" ? "Missing Control" : "Fix Plan"}
          </div>
        </div>
      )}

      <div className={styles.panelBody}>
        {mode === "missing" && missingItem && (
          <div className={styles.subBox}>
            <div className={styles.subBoxTitle}>Missing Element Details</div>
            <p><strong>Role:</strong> {missingItem.role}</p>
            {missingItem.location && <p><strong>Design location:</strong> {missingItem.location}</p>}
            <p>{missingItem.reason || "No live DOM element matched this design control."}</p>
          </div>
        )}

        {mode === "all_fix" && (
          <FixTab
            audit={audit}
            controlId={null}
            mode="all_broken"
            auth={auth}
            onAuthError={onAuthError}
          />
        )}

        {mode === "control" && control && activeTab === "overview" && (
          <>
            <div className={styles.subBox}>
              <div className={styles.rowBetween}>
                <span className={styles.subBoxTitle}>Deterministic Verdict</span>
                {result ? <VerdictPill status={result.deterministic_verdict.status} /> : <span className={styles.badge}>Not run yet</span>}
              </div>
              {result ? (
                <>
                  <p style={{ fontSize: 12 }}>{result.deterministic_verdict.reason}</p>
                  <p className={styles.hint}>
                    Confidence: <strong>{result.deterministic_verdict.confidence}</strong> ·{" "}
                    Tries: {result.tries} · {result.duration_ms} ms
                  </p>
                  {result.deterministic_verdict.limitations.length > 0 && (
                    <p className={styles.hint}>
                      Limitations: {result.deterministic_verdict.limitations.join(" ")}
                    </p>
                  )}
                </>
              ) : (
                <p className={styles.hint}>Select and run the audit to test this control.</p>
              )}
            </div>

            <div className={styles.subBox}>
              <div className={styles.subBoxTitle}>
                Gemma 4 AI Assessment {ai?.model ? `(${ai.model})` : ""}
              </div>
              {!ai ? (
                <p className={styles.hint}>No AI assessment recorded yet.</p>
              ) : ai.status === "completed" ? (
                <>
                  <p style={{ fontSize: 12 }}>{ai.explanation}</p>
                  {ai.agrees_with_deterministic === false && (
                    <div className={styles.warnBox}>
                      <strong>Disagrees with deterministic verdict:</strong> suggested{" "}
                      <code>{ai.suggested_status ?? "review"}</code>. {ai.disagreement_reason}
                    </div>
                  )}
                  {ai.potential_issue && (
                    <p className={styles.hint}>
                      <strong>Potential issue:</strong> {ai.potential_issue}
                    </p>
                  )}
                  {ai.uncertainty && (
                    <p className={styles.hint}>
                      <strong>Uncertainty:</strong> {ai.uncertainty}
                    </p>
                  )}
                </>
              ) : (
                <p className={styles.hint}>
                  [{ai.status}] {ai.error_message || ai.explanation}
                </p>
              )}
            </div>

            <div className={styles.subBox}>
              <div className={styles.subBoxTitle}>Element Metadata</div>
              <p className={styles.hint}>
                Box: ({Math.round(control.box.x)}, {Math.round(control.box.y)}) ·{" "}
                {Math.round(control.box.w)}×{Math.round(control.box.h)}
              </p>
              {control.href && <p className={styles.hint}>href: {control.href}</p>}
              {control.input_type && <p className={styles.hint}>input_type: {control.input_type}</p>}
              <p className={styles.hint}>Expected: {plan?.expected_change || "(none)"}</p>
            </div>
          </>
        )}

        {mode === "control" && control && activeTab === "evidence" && (
          <>
            {audit && (
              <div className={styles.subBox}>
                <div className={styles.subBoxTitle}>Before & After Screenshots</div>
                <div className={styles.thumbPair}>
                  <div>
                    <span className={styles.fieldLabel}>Before</span>
                    <AuthImage
                      runId={audit.id}
                      imageName={result?.before_image}
                      auth={auth}
                      alt={`Before screenshot for ${control.name}`}
                      className={styles.sliceImg}
                      onClick={onLightbox}
                    />
                  </div>
                  <div>
                    <span className={styles.fieldLabel}>After</span>
                    <AuthImage
                      runId={audit.id}
                      imageName={result?.after_image}
                      auth={auth}
                      alt={`After screenshot for ${control.name}`}
                      className={styles.sliceImg}
                      onClick={onLightbox}
                    />
                  </div>
                </div>
              </div>
            )}

            <div className={styles.subBox}>
              <div className={styles.subBoxTitle}>URL & Interaction</div>
              <p className={styles.hint}>Action: {result?.interaction_type || "none"}</p>
              <p className={styles.hint}>Initial URL: {result?.initial_url || "—"}</p>
              <p className={styles.hint}>Final URL: {result?.final_url || "—"}</p>
              <p className={styles.hint}>SSRF blocked request: {String(result?.blocked_request ?? false)}</p>
            </div>

            <div className={styles.subBox}>
              <div className={styles.subBoxTitle}>DOM State Diffs ({result?.diffs.length ?? 0})</div>
              {result && result.diffs.length > 0 ? (
                <ul className={styles.list}>
                  {result.diffs.map((d, i) => (
                    <li key={i}>{d}</li>
                  ))}
                </ul>
              ) : (
                <p className={styles.hint}>No observable DOM, style, URL, or event diffs.</p>
              )}
            </div>

            {result && result.setup_diffs.length > 0 && (
              <div className={styles.subBox}>
                <div className={styles.subBoxTitle}>Setup Diffs</div>
                <ul className={styles.list}>
                  {result.setup_diffs.map((d, i) => (
                    <li key={i}>{d}</li>
                  ))}
                </ul>
              </div>
            )}

            {result && result.actions.length > 0 && (
              <div className={styles.subBox}>
                <div className={styles.subBoxTitle}>Action Log</div>
                <ul className={styles.list}>
                  {result.actions.map((a, i) => (
                    <li key={i}>{a}</li>
                  ))}
                </ul>
              </div>
            )}

            {result && result.errors.length > 0 && (
              <div className={styles.errBox}>
                <strong>Console / Page Errors:</strong>
                <ul className={styles.list}>
                  {result.errors.map((e, i) => (
                    <li key={i}>{e}</li>
                  ))}
                </ul>
              </div>
            )}
          </>
        )}

        {mode === "control" && control && activeTab === "steps" && (
          <div className={styles.subBox}>
            <div className={styles.subBoxTitle}>Override Plan & Setup Steps (0–6)</div>
            <label className={styles.field}>
              <span className={styles.fieldLabel}>Purpose ({purpose.length}/240)</span>
              <input
                className={styles.input}
                maxLength={240}
                value={purpose}
                onChange={(e) => setPurpose(e.target.value)}
              />
            </label>
            <label className={styles.field}>
              <span className={styles.fieldLabel}>Expected Change ({expected.length}/320)</span>
              <textarea
                className={styles.textarea}
                maxLength={320}
                value={expected}
                onChange={(e) => setExpected(e.target.value)}
              />
            </label>

            <div className={styles.rowBetween}>
              <span className={styles.fieldLabel}>Setup steps ({steps.length}/6)</span>
              <button
                type="button"
                className={`${styles.btn} ${styles.btnSmall}`}
                disabled={steps.length >= 6}
                onClick={addStep}
              >
                + Add step
              </button>
            </div>

            {steps.map((st, idx) => (
              <div key={idx} className={styles.subBox}>
                <div className={styles.row}>
                  <select
                    className={styles.select}
                    style={{ width: 92 }}
                    value={st.kind}
                    onChange={(e) =>
                      setSteps((prev) =>
                        prev.map((item, i) =>
                          i === idx ? { ...item, kind: e.target.value as "click" | "type" } : item
                        )
                      )
                    }
                  >
                    <option value="click">Click</option>
                    <option value="type">Type</option>
                  </select>
                  <select
                    className={styles.select}
                    style={{ flex: 1 }}
                    value={st.control_id}
                    onChange={(e) =>
                      setSteps((prev) =>
                        prev.map((item, i) =>
                          i === idx ? { ...item, control_id: Number(e.target.value) } : item
                        )
                      )
                    }
                  >
                    {allControls.map((c) => (
                      <option key={c.id} value={c.id}>
                        #{c.id} {c.name}
                      </option>
                    ))}
                  </select>
                  <button
                    type="button"
                    className={`${styles.btn} ${styles.btnSmall}`}
                    onClick={() => setSteps((prev) => prev.filter((_, i) => i !== idx))}
                    aria-label="Remove setup step"
                  >
                    ×
                  </button>
                </div>
                {st.kind === "type" && (
                  <input
                    className={styles.input}
                    maxLength={120}
                    placeholder="Text to type..."
                    value={st.text}
                    onChange={(e) =>
                      setSteps((prev) =>
                        prev.map((item, i) => (i === idx ? { ...item, text: e.target.value } : item))
                      )
                    }
                  />
                )}
              </div>
            ))}

            <div className={styles.row}>
              <button
                type="button"
                className={`${styles.btn} ${styles.btnSmall}`}
                onClick={() => {
                  onSaveOverrides(purpose, expected, steps);
                  setSavedFlag(true);
                  window.setTimeout(() => setSavedFlag(false), 1200);
                }}
              >
                {savedFlag ? "Saved!" : "Save overrides"}
              </button>
              <button
                type="button"
                className={`${styles.btn} ${styles.btnSmall}`}
                onClick={onResetOverrides}
              >
                Reset
              </button>
              <button
                type="button"
                className={`${styles.btn} ${styles.btnSmall} ${styles.btnAmber}`}
                disabled={!canRetest || retesting}
                onClick={() => onRetest(purpose, expected, steps)}
              >
                {retesting ? "Re-testing..." : "Re-test control"}
              </button>
            </div>
          </div>
        )}

        {mode === "control" && control && activeTab === "fix" && (
          <FixTab
            audit={audit}
            controlId={control.id}
            mode="single"
            auth={auth}
            defaultExplanation={ai?.status === "completed" ? ai.explanation : undefined}
            defaultSuggestedFix={ai?.status === "completed" ? ai.suggested_fix : undefined}
            defaultGuidance={ai?.status === "completed" ? ai.technical_guidance : undefined}
            onAuthError={onAuthError}
          />
        )}
      </div>
    </aside>
  );
}
