"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { AuthImage } from "@/components/AuthImage";
import { LoadingDots } from "@/components/LoadingDots";
import {
  IconCheckCircle,
  IconClose,
  IconCopy,
  IconHourglass,
  IconInfo,
  IconPlus,
  IconRefresh,
  IconSpark,
} from "@/components/Icons";
import { buildFixPrompt, formatHumanDiff, splitHumanReason } from "@/lib/ReportExport";
import type { Audit, AuthCredentials, Control, FixResponse, Plan, Result, Step } from "@/lib/types";
import { StatusPill, type CardStatus } from "./ControlCardNode";
import styles from "./workspace.module.css";

export type DetailTab = "overview" | "evidence" | "steps" | "fix";

interface DetailPanelProps {
  mode: "control" | "missing" | "all_fix";
  control?: Control | null;
  allControls?: Control[];
  missingLabel?: string | null;
  plan?: Plan | null;
  result?: Result | null;
  status: CardStatus;
  activeTab: DetailTab;
  onTabChange: (tab: DetailTab) => void;
  expectedOverride: string;
  purposeOverride: string;
  setupStepsOverride?: Step[];
  canEditExpected: boolean;
  canRetest: boolean;
  retesting: boolean;
  onSaveControlInfo: (controlId: number, expected: string, purpose: string, setupSteps?: Step[]) => void;
  onRetestControl: (controlId: number, expected: string, purpose: string, setupSteps?: Step[]) => void;
  auth: AuthCredentials | null;
  auditId: string | null;
  audit?: Audit | null;
  fixData: FixResponse | null;
  fixLoading: boolean;
  fixError: string | null;
  fixShowSampleLink?: boolean;
  onAskFix: () => void;
  onCopyText: (text: string, key: string) => void;
  copiedKey: string | null;
  onEnlarge: (src: string) => void;
  onClose: () => void;
}

export function DetailPanel({
  mode,
  control,
  allControls = [],
  missingLabel,
  plan,
  result,
  status,
  activeTab,
  onTabChange,
  expectedOverride,
  purposeOverride,
  setupStepsOverride,
  canEditExpected,
  canRetest,
  retesting,
  onSaveControlInfo,
  onRetestControl,
  auth,
  auditId,
  audit,
  fixData,
  fixLoading,
  fixError,
  fixShowSampleLink,
  onAskFix,
  onCopyText,
  copiedKey,
  onEnlarge,
  onClose,
}: DetailPanelProps) {
  const [expandedGroup, setExpandedGroup] = useState<number | null>(0);
  useEffect(() => {
    setExpandedGroup(0);
  }, [control?.id, mode]);
  const currentExpected = expectedOverride || result?.expected_change || plan?.expected_change || "";
  const currentPurpose = purposeOverride || plan?.purpose || "";
  const currentSteps: Step[] = setupStepsOverride !== undefined ? setupStepsOverride : (plan?.setup_steps || []);
  const [draftExpected, setDraftExpected] = useState(currentExpected);
  const [draftPurpose, setDraftPurpose] = useState(currentPurpose);
  const [draftSteps, setDraftSteps] = useState<Step[]>(currentSteps);
  const [savedFlag, setSavedFlag] = useState(false);

  const otherControls = allControls.filter((c) => !control || c.id !== control.id);
  const hasAnyOverride = Boolean(expectedOverride || purposeOverride || setupStepsOverride !== undefined);

  useEffect(() => {
    setDraftExpected(expectedOverride || result?.expected_change || plan?.expected_change || "");
    setDraftPurpose(purposeOverride || plan?.purpose || "");
    setDraftSteps(setupStepsOverride !== undefined ? setupStepsOverride : (plan?.setup_steps || []));
    setSavedFlag(false);
  }, [control?.id, expectedOverride, purposeOverride, setupStepsOverride, result?.expected_change, plan?.expected_change, plan?.purpose, plan?.setup_steps]);

  const handleAddStep = () => {
    if (draftSteps.length >= 6 || otherControls.length === 0) return;
    const lowerName = (control?.name || "").toLowerCase();
    const textInput = otherControls.find(
      (c) =>
        (c.role === "searchbox" || c.role === "textbox") &&
        (lowerName.includes("search") ? c.name.toLowerCase().includes("search") : true)
    ) || otherControls.find((c) => c.role === "searchbox" || c.role === "textbox");
    if (textInput) {
      setDraftSteps((prev) => [
        ...prev,
        {
          kind: "type",
          control_id: textInput.id,
          text: lowerName.includes("search") || textInput.role === "searchbox" ? "sample query" : "UIAutopsy sample",
        },
      ]);
    } else {
      setDraftSteps((prev) => [...prev, { kind: "click", control_id: otherControls[0].id }]);
    }
    setSavedFlag(false);
  };

  const handleUpdateStep = (idx: number, patch: Partial<Step>) => {
    setDraftSteps((prev) =>
      prev.map((s, i) => {
        if (i !== idx) return s;
        const next = { ...s, ...patch };
        if (next.kind === "click") delete next.text;
        else if (next.text === undefined) next.text = "";
        return next;
      })
    );
    setSavedFlag(false);
  };

  const handleRemoveStep = (idx: number) => {
    setDraftSteps((prev) => prev.filter((_, i) => i !== idx));
    setSavedFlag(false);
  };

  const normalizeDraftSteps = (): Step[] =>
    draftSteps.slice(0, 6).map((s) =>
      s.kind === "type"
        ? { kind: "type", control_id: s.control_id, text: (s.text || "").slice(0, 120) }
        : { kind: "click", control_id: s.control_id }
    );

  const title =
    mode === "all_fix"
      ? "Gemma 4 Fix Plan"
      : mode === "missing"
      ? missingLabel || "Missing control"
      : control
      ? `#${String(control.id).padStart(2, "0")} · ${control.name}`
      : "Control details";

  const showTabs = mode === "control";

  return (
    <aside
      className={styles.detailPanel}
      role="dialog"
      aria-label={title}
    >
      <div className={styles.detailHead}>
        <div className={styles.detailHeadText}>
          <div className={styles.detailTitle}>{title}</div>
          <div className={styles.detailSub}>
            {mode === "control" && control && (
              <>
                <span className={styles.cardRolePill}>{control.role}</span>
                <StatusPill status={status} />
                {result && (
                  <span className={styles.microTag}>
                    {result.decided_by === "code" ? "Code" : "AI judgement"}
                  </span>
                )}
              </>
            )}
            {mode === "missing" && <StatusPill status="missing" />}
            {mode === "all_fix" && (
              <span className={styles.microTagAmber}>
                <IconSpark size={11} /> Gemma 4 only
              </span>
            )}
          </div>
        </div>
        <button
          type="button"
          className={styles.drawerClose}
          onClick={onClose}
          aria-label="Close detail panel"
        >
          <IconClose size={16} />
        </button>
      </div>

      {showTabs && (
        <div className={styles.tabBar} role="tablist" aria-label="Control detail tabs">
          {(
            [
              { id: "overview", label: "Overview" },
              { id: "evidence", label: "Evidence" },
              { id: "steps", label: "Steps" },
              { id: "fix", label: "Fix" },
            ] as { id: DetailTab; label: string }[]
          ).map((t) => (
            <button
              key={t.id}
              type="button"
              role="tab"
              aria-selected={activeTab === t.id}
              className={`${styles.tabBtn} ${activeTab === t.id ? styles.tabBtnActive : ""}`}
              onClick={() => onTabChange(t.id)}
            >
              {t.label}
            </button>
          ))}
        </div>
      )}

      <div className={styles.detailBody}>
        {mode === "missing" && (
          <div className={styles.detailSection}>
            <div className={styles.detailLabel}>Design mismatch</div>
            <p className={styles.detailText}>
              Gemma 4 spotted <strong>{missingLabel}</strong> in the uploaded design image, but Playwright did not find a matching visible clickable control on the live page.
            </p>
            <div className={styles.detailNotice}>
              <IconInfo size={14} />
              <span>Check whether this control is missing, hidden behind a menu, or rendered as a non-clickable element.</span>
            </div>
          </div>
        )}

        {mode === "control" && activeTab === "overview" && (
          <>
            <div className={styles.detailSection}>
              <div className={styles.promptHead}>
                <span className={styles.detailLabel}>Purpose & expected behaviour</span>
                {hasAnyOverride && (
                  <span className={styles.microTagAmber}>Custom</span>
                )}
              </div>
              {canEditExpected && control ? (
                <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
                  <label className={styles.miniField}>
                    <span>Button purpose ({draftPurpose.length}/240)</span>
                    <input
                      type="text"
                      className={styles.miniInput}
                      maxLength={240}
                      value={draftPurpose}
                      onChange={(e) => {
                        setDraftPurpose(e.target.value);
                        setSavedFlag(false);
                      }}
                      placeholder="What is this button for?"
                      aria-label="Button purpose"
                    />
                  </label>
                  <label className={styles.miniField}>
                    <span>Expected behaviour after click ({draftExpected.length}/320)</span>
                    <textarea
                      className={styles.miniTextarea}
                      maxLength={320}
                      value={draftExpected}
                      onChange={(e) => {
                        setDraftExpected(e.target.value);
                        setSavedFlag(false);
                      }}
                      placeholder="Describe exactly what should happen after clicking this control..."
                      aria-label="Expected behaviour after click"
                    />
                  </label>

                  <div className={styles.setupEditor}>
                    <div className={styles.promptHead}>
                      <span className={styles.setupEditorTitle}>
                        Steps before clicking ({draftSteps.length}/6)
                      </span>
                      <button
                        type="button"
                        className={styles.setupAddBtn}
                        disabled={retesting || draftSteps.length >= 6 || otherControls.length === 0}
                        onClick={handleAddStep}
                      >
                        <IconPlus size={11} />
                        Add step
                      </button>
                    </div>
                    {draftSteps.length === 0 ? (
                      <p className={styles.setupHint}>
                        Optional: type into an input field or click another control first (for example, enter a value or open a menu before testing this button).
                      </p>
                    ) : (
                      <div className={styles.setupList}>
                        {draftSteps.map((step, idx) => (
                          <div key={idx} className={styles.setupStepCard}>
                            <div className={styles.setupStepRow}>
                              <span className={styles.setupStepNum}>{idx + 1}</span>
                              <select
                                className={styles.setupSelectKind}
                                value={step.kind}
                                aria-label={`Step ${idx + 1} action`}
                                onChange={(e) =>
                                  handleUpdateStep(idx, { kind: e.target.value as "click" | "type" })
                                }
                              >
                                <option value="type">Type</option>
                                <option value="click">Click</option>
                              </select>
                              <select
                                className={styles.setupSelectTarget}
                                value={step.control_id}
                                aria-label={`Step ${idx + 1} target control`}
                                onChange={(e) =>
                                  handleUpdateStep(idx, { control_id: Number(e.target.value) })
                                }
                              >
                                {otherControls.map((c) => (
                                  <option key={c.id} value={c.id}>
                                    #{String(c.id).padStart(2, "0")} · {c.name} ({c.role})
                                  </option>
                                ))}
                              </select>
                              <button
                                type="button"
                                className={styles.setupDelBtn}
                                aria-label={`Remove step ${idx + 1}`}
                                onClick={() => handleRemoveStep(idx)}
                              >
                                <IconClose size={11} />
                              </button>
                            </div>
                            {step.kind === "type" && (
                              <input
                                type="text"
                                className={styles.miniInput}
                                maxLength={120}
                                value={step.text || ""}
                                aria-label={`Step ${idx + 1} text to type`}
                                placeholder="Text to type (e.g. sample query)"
                                onChange={(e) => handleUpdateStep(idx, { text: e.target.value })}
                              />
                            )}
                          </div>
                        ))}
                      </div>
                    )}
                  </div>

                  <div className={styles.promptHead} style={{ flexWrap: "wrap", gap: 6 }}>
                    <span className={styles.mutedSmall}>
                      {retesting ? (
                        <>
                          Re-auditing this button in Chromium + Gemma 4
                          <LoadingDots />
                        </>
                      ) : savedFlag
                        ? canRetest
                          ? "Saved! Click Re-audit to re-test this button."
                          : "Saved! Setup steps & info apply on Start audit."
                        : canRetest
                        ? "Personalize info, setup steps & re-audit"
                        : "Edit button info & setup steps before audit"}
                    </span>
                    <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                      {hasAnyOverride && (
                        <button
                          type="button"
                          className={styles.navBtn}
                          disabled={retesting}
                          onClick={() => {
                            onSaveControlInfo(control.id, "", "", undefined);
                            setSavedFlag(false);
                          }}
                        >
                          Reset
                        </button>
                      )}
                      <button
                        type="button"
                        className={`${styles.navBtn} ${!canRetest && !savedFlag ? styles.navBtnAmber : ""}`}
                        disabled={retesting}
                        onClick={() => {
                          onSaveControlInfo(
                            control.id,
                            draftExpected.trim(),
                            draftPurpose.trim(),
                            normalizeDraftSteps()
                          );
                          setSavedFlag(true);
                        }}
                      >
                        <IconCheckCircle size={12} />
                        {savedFlag ? "Saved" : "Save"}
                      </button>
                      {canRetest && (
                        <button
                          type="button"
                          className={`${styles.navBtn} ${styles.navBtnAmber}`}
                          disabled={retesting}
                          onClick={() => {
                            const steps = normalizeDraftSteps();
                            onSaveControlInfo(control.id, draftExpected.trim(), draftPurpose.trim(), steps);
                            onRetestControl(control.id, draftExpected.trim(), draftPurpose.trim(), steps);
                          }}
                        >
                          {retesting ? <IconHourglass size={12} /> : <IconRefresh size={12} />}
                          {retesting ? (
                            <>
                              Re-auditing
                              <LoadingDots />
                            </>
                          ) : (
                            "Re-audit this button"
                          )}
                        </button>
                      )}
                    </div>
                  </div>
                </div>
              ) : (
                <>
                  <p className={styles.detailText}>
                    {currentExpected || "Not scanned by Gemma yet."}
                  </p>
                  {currentPurpose && (
                    <div className={styles.detailSection} style={{ marginTop: 6 }}>
                      <div className={styles.detailLabel}>Purpose</div>
                      <p className={styles.detailText}>{currentPurpose}</p>
                    </div>
                  )}
                </>
              )}
            </div>

            {auditId && (result?.before_image || result?.after_image) && (
              <div className={styles.detailSection}>
                <div className={styles.promptHead}>
                  <span className={styles.detailLabel}>Before / After proof</span>
                  <button
                    type="button"
                    className={styles.linkTabBtn}
                    onClick={() => onTabChange("evidence")}
                  >
                    Open full view →
                  </button>
                </div>
                <div className={styles.overviewShotGrid}>
                  {result.before_image && (
                    <figure className={styles.evidenceBox}>
                      <figcaption className={styles.evidenceCap}>Before</figcaption>
                      <AuthImage
                        auth={auth}
                        runId={auditId}
                        imageName={result.before_image}
                        alt={`Before click screenshot for ${control?.name || "control"}`}
                        className={styles.evidenceImg}
                        onClick={onEnlarge}
                      />
                    </figure>
                  )}
                  {result.after_image && (
                    <figure
                      className={`${styles.evidenceBox} ${
                        result.status === "broken"
                          ? styles.evidenceBroken
                          : result.status === "works"
                          ? styles.evidenceWorks
                          : styles.evidenceUnclear
                      }`}
                    >
                      <figcaption className={styles.evidenceCap}>After</figcaption>
                      <AuthImage
                        auth={auth}
                        runId={auditId}
                        imageName={result.after_image}
                        alt={`After click screenshot for ${control?.name || "control"}`}
                        className={styles.evidenceImg}
                        onClick={onEnlarge}
                      />
                    </figure>
                  )}
                </div>
              </div>
            )}

            <div className={styles.detailSection}>
              <div className={styles.detailLabel}>Verdict</div>
              {result ? (() => {
                const { headline, note } = splitHumanReason(
                  result.reason,
                  result.status,
                  Boolean(result.diffs?.length)
                );
                const highlights = (result.diffs || []).slice(0, 4).map(formatHumanDiff).filter(Boolean);
                return (
                  <div className={styles.verdictCard}>
                    <div className={styles.verdictCardTop}>
                      <StatusPill status={status} />
                      <span className={styles.microTag}>
                        {result.decided_by === "code" ? "Decided by Code" : "AI judgement"}
                      </span>
                      <span className={styles.mutedSmall}>
                        {result.tries} {result.tries === 1 ? "try" : "tries"}
                      </span>
                    </div>
                    <p className={styles.detailText}>{headline}</p>
                    {highlights.length > 0 && (
                      <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
                        <span className={styles.detailLabel} style={{ fontSize: 10 }}>
                          What changed
                        </span>
                        <ul className={styles.stepList} style={{ margin: 0 }}>
                          {highlights.map((item, i) => (
                            <li key={i}>{item}</li>
                          ))}
                        </ul>
                      </div>
                    )}
                    {note && (
                      <div className={styles.detailNotice} style={{ marginTop: 4 }}>
                        <IconInfo size={14} />
                        <span>{note}</span>
                      </div>
                    )}
                  </div>
                );
              })() : (
                <p className={styles.detailText}>
                  {status === "skipped"
                    ? "Unticked — this control will be skipped unless you re-tick it before auditing."
                    : status === "testing"
                    ? (
                      <>
                        Currently being tested in a fresh headless Chromium context
                        <LoadingDots />
                      </>
                    )
                    : "Not tested yet. Click Start audit to test this control."}
                </p>
              )}
            </div>

            {plan?.risky && (
              <div className={styles.detailNotice}>
                <IconInfo size={14} />
                <span>Marked risky (may delete, send, pay, or log out). Starts unticked by default.</span>
              </div>
            )}

            {control && (
              <div className={styles.detailSection}>
                <div className={styles.detailLabel}>Bounds & selector</div>
                <div className={styles.kvLine}>
                  <span>Position</span>
                  <code>
                    {Math.round(control.box.x)}, {Math.round(control.box.y)} ({Math.round(control.box.w)}×{Math.round(control.box.h)})
                  </code>
                </div>
                <div className={styles.kvLine}>
                  <span>Locator</span>
                  <code className={styles.codeBreak}>{control.locator}</code>
                </div>
              </div>
            )}
          </>
        )}

        {mode === "control" && activeTab === "evidence" && (
          <div className={styles.detailSection}>
            <div className={styles.detailLabel}>Before & after screenshots (click to enlarge)</div>
            {auditId && (result?.before_image || result?.after_image) ? (
              <div className={styles.evidenceStack}>
                {result.before_image && (
                  <figure className={styles.evidenceBox}>
                    <figcaption className={styles.evidenceCap}>Before click</figcaption>
                    <AuthImage
                      auth={auth}
                      runId={auditId}
                      imageName={result.before_image}
                      alt={`Before click screenshot for ${control?.name || "control"}`}
                      className={styles.evidenceImg}
                      onClick={onEnlarge}
                    />
                  </figure>
                )}
                {result.after_image && (
                  <figure
                    className={`${styles.evidenceBox} ${
                      result.status === "broken"
                        ? styles.evidenceBroken
                        : result.status === "works"
                        ? styles.evidenceWorks
                        : styles.evidenceUnclear
                    }`}
                  >
                    <figcaption className={styles.evidenceCap}>After click</figcaption>
                    <AuthImage
                      auth={auth}
                      runId={auditId}
                      imageName={result.after_image}
                      alt={`After click screenshot for ${control?.name || "control"}`}
                      className={styles.evidenceImg}
                      onClick={onEnlarge}
                    />
                  </figure>
                )}
              </div>
            ) : (
              <p className={styles.detailText}>
                No before/after screenshots yet. Run the audit on this control to capture visual proof.
              </p>
            )}
          </div>
        )}

        {mode === "control" && activeTab === "steps" && (
          <>
            <div className={styles.detailSection}>
              <div className={styles.detailLabel}>Actions performed</div>
              {result?.actions_log && result.actions_log.length > 0 ? (
                <ol className={styles.stepList}>
                  {result.actions_log.map((step, i) => (
                    <li key={i}>{step}</li>
                  ))}
                </ol>
              ) : plan?.setup_steps && plan.setup_steps.length > 0 ? (
                <ol className={styles.stepList}>
                  {plan.setup_steps.map((s, i) => (
                    <li key={i}>
                      Planned setup: {s.kind} on #{s.control_id}
                      {s.text ? ` ('${s.text}')` : ""}
                    </li>
                  ))}
                </ol>
              ) : (
                <p className={styles.detailText}>No setup steps needed — direct click action.</p>
              )}
            </div>

            <div className={styles.detailSection}>
              <div className={styles.detailLabel}>Measured DOM / state changes</div>
              {result?.diffs && result.diffs.length > 0 ? (
                <ul className={styles.stepList}>
                  {result.diffs.map((d, i) => (
                    <li key={i}>{d}</li>
                  ))}
                </ul>
              ) : (
                <p className={styles.detailText}>
                  {result ? "No observable DOM, URL, storage, or style changes were recorded." : "Not tested yet."}
                </p>
              )}
            </div>

            <div className={styles.detailSection}>
              <div className={styles.detailLabel}>Errors & warnings</div>
              {result?.errors && result.errors.length > 0 ? (
                <ul className={`${styles.stepList} ${styles.errorList}`}>
                  {result.errors.map((err, i) => (
                    <li key={i}>{err}</li>
                  ))}
                </ul>
              ) : (
                <p className={styles.detailText}>No console, page, or blocked-request errors recorded.</p>
              )}
            </div>
          </>
        )}

        {(mode === "all_fix" || (mode === "control" && activeTab === "fix")) && (() => {
          const targetLabel =
            mode === "all_fix"
              ? "all broken controls"
              : control
              ? `#${String(control.id).padStart(2, "0")} ${control.name}`
              : "this control";
          const evidencePrompt = audit
            ? buildFixPrompt(audit, mode === "control" ? control?.id : undefined)
            : null;
          const evidencePromptCopyKey =
            mode === "all_fix"
              ? "evidence-prompt-all"
              : `evidence-prompt-${control?.id ?? "none"}`;
          const gemmaPromptCopyKey =
            mode === "all_fix"
              ? "fix-prompt-all"
              : `fix-prompt-${control?.id ?? "none"}`;
          const isUnclear = mode === "control" && result?.status === "unclear";
          const askBtnLabel = isUnclear
            ? "Ask Gemma 4 to analyse & write prompt"
            : mode === "all_fix"
            ? "Ask Gemma 4 for combined fix plan"
            : `Ask Gemma 4 for ${control ? `#${String(control.id).padStart(2, "0")} fix` : "a fix"}`;

          return (
            <div className={styles.detailSection} style={{ display: "flex", flexDirection: "column", gap: 12 }}>
              <div className={styles.fixBlock}>
                <div className={styles.detailLabel}>
                  Target: {targetLabel}
                </div>
                {mode === "control" && result ? (() => {
                  const { headline, note } = splitHumanReason(
                    result.reason,
                    result.status,
                    Boolean(result.diffs?.length)
                  );
                  const highlights = (result.diffs || []).slice(0, 4).map(formatHumanDiff).filter(Boolean);
                  return (
                    <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                      <p className={styles.detailText}>
                        <strong>
                          {isUnclear
                            ? `Real control clicked (${result.tries} ${result.tries === 1 ? "try" : "tries"}):`
                            : `${result.status.toUpperCase()} (${result.decided_by === "ai" ? "Gemma 4 AI" : "Code check"}):`}
                        </strong>{" "}
                        {headline}
                      </p>
                      {highlights.length > 0 && (
                        <ul className={styles.stepList} style={{ margin: 0 }}>
                          {highlights.map((item, i) => (
                            <li key={i}>{item}</li>
                          ))}
                        </ul>
                      )}
                      {note && (
                        <span className={styles.mutedSmall}>{note}</span>
                      )}
                    </div>
                  );
                })() : mode === "control" ? (
                  <p className={styles.detailText}>
                    This control has not been tested in an audit run yet. Run the audit first to capture real after-click behaviour.
                  </p>
                ) : null}
              </div>

              {fixLoading && (
                <div className={styles.detailNotice}>
                  <IconHourglass size={15} />
                  <span>
                    Asking Gemma 4 about {targetLabel}
                    <LoadingDots />
                  </span>
                </div>
              )}

              {fixError && (
                <div className={styles.miniError} role="alert" style={{ display: "flex", flexDirection: "column", gap: 10 }}>
                  <span>{fixError}</span>
                  <div style={{ display: "flex", alignItems: "center", flexWrap: "wrap", gap: 10 }}>
                    <button
                      type="button"
                      className={`${styles.navBtn} ${styles.navBtnAmber}`}
                      disabled={fixLoading}
                      onClick={onAskFix}
                    >
                      <IconRefresh size={12} />
                      Retry for {targetLabel}
                    </button>
                    {fixShowSampleLink && (
                      <Link href="/sample" className={styles.sampleInlineLink}>
                        View sample report →
                      </Link>
                    )}
                  </div>
                </div>
              )}

              {!fixLoading && !fixData && !fixError && (
                <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
                  <p className={styles.detailText}>
                    {isUnclear
                      ? "Generate a Gemma 4 analysis & coding-agent prompt tailored specifically to this clicked control and its observed after-behaviour. You can also attach code files or screenshots in the bottom bar."
                      : `Ask Gemma 4 to analyse ${targetLabel} and write a dedicated fix prompt. You can also attach code files or screenshots in the bottom bar.`}
                  </p>
                  <button
                    type="button"
                    className={styles.scanPrimaryBtn}
                    onClick={onAskFix}
                  >
                    <IconSpark size={14} />
                    {askBtnLabel}
                  </button>
                </div>
              )}

              {fixData && !fixLoading && (
                <div className={styles.fixContent}>
                  {fixData.cause_is_guess && (
                    <div className={styles.detailNotice}>
                      <IconInfo size={14} />
                      <span>No source code was attached, so the cause below is a guess based on visible behaviour only.</span>
                    </div>
                  )}

                  <div className={styles.fixBlock}>
                    <div className={styles.detailLabel}>Likely cause ({targetLabel})</div>
                    <p className={styles.detailText}>{fixData.likely_cause}</p>
                  </div>

                  <div className={styles.fixBlock}>
                    <div className={styles.detailLabel}>Suggested change</div>
                    <p className={styles.detailText}>{fixData.suggested_change}</p>
                  </div>

                  {fixData.grouped_issues.length > 0 && (
                    <div className={styles.fixBlock}>
                      <div className={styles.detailLabel}>
                        Grouped issues ({fixData.grouped_issues.length})
                      </div>
                      <div className={styles.groupList}>
                        {fixData.grouped_issues.map((g, idx) => (
                          <div key={idx} className={styles.groupCard}>
                            <button
                              type="button"
                              className={styles.groupToggle}
                              onClick={() => setExpandedGroup(expandedGroup === idx ? null : idx)}
                            >
                              <strong>{g.group_title}</strong>
                              <span className={styles.mutedSmall}>
                                {g.control_ids.length > 0
                                  ? `#${g.control_ids.join(", #")}`
                                  : "general"}
                              </span>
                            </button>
                            {expandedGroup === idx && (
                              <p className={styles.detailText} style={{ padding: "0 10px 10px" }}>
                                {g.summary}
                              </p>
                            )}
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  <div className={styles.fixBlock}>
                    <div className={styles.promptHead}>
                      <span className={styles.detailLabel}>Gemma 4 fix prompt</span>
                      <div style={{ display: "flex", gap: 6 }}>
                        <button
                          type="button"
                          className={styles.navBtn}
                          disabled={fixLoading}
                          onClick={onAskFix}
                          title="Generate a fresh Gemma 4 fix plan for this control"
                        >
                          <IconRefresh size={12} />
                          Regenerate
                        </button>
                        <button
                          type="button"
                          className={styles.navBtn}
                          onClick={() => onCopyText(fixData.copy_prompt, gemmaPromptCopyKey)}
                        >
                          <IconCopy size={12} />
                          {copiedKey === gemmaPromptCopyKey ? "Copied!" : "Copy"}
                        </button>
                      </div>
                    </div>
                    <pre className={styles.promptPre}>{fixData.copy_prompt}</pre>
                    <span className={styles.mutedSmall}>
                      Generated by {fixData.model || "Gemma 4"}. Changes are never applied automatically — click Run again after you fix your app.
                    </span>
                  </div>
                </div>
              )}

              {evidencePrompt && (mode === "all_fix" || Boolean(result)) && (
                <div className={styles.fixBlock}>
                  <div className={styles.promptHead}>
                    <span className={styles.detailLabel}>
                      {isUnclear
                        ? "Observed-behaviour review prompt (instant)"
                        : mode === "all_fix"
                        ? "All broken & unclear prompt (instant)"
                        : "Evidence-based prompt (instant)"}
                    </span>
                    <button
                      type="button"
                      className={styles.navBtn}
                      onClick={() => onCopyText(evidencePrompt, evidencePromptCopyKey)}
                    >
                      <IconCopy size={12} />
                      {copiedKey === evidencePromptCopyKey ? "Copied!" : "Copy"}
                    </button>
                  </div>
                  <pre className={styles.promptPre}>{evidencePrompt}</pre>
                  <span className={styles.mutedSmall}>
                    Built directly from this control&apos;s real Playwright clicks, measured DOM diffs, and audit verdict — available even while Gemma 4 is overloaded.
                  </span>
                </div>
              )}
            </div>
          );
        })()}
      </div>
    </aside>
  );
}
