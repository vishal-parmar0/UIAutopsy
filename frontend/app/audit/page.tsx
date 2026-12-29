"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { AuthImage } from "../../components/AuthImage";
import {
  BrandMark,
  IconCancel,
  IconCheckCircle,
  IconHelp,
  IconVisibilityOff,
} from "../../components/Icons";
import { LoadingDots } from "../../components/LoadingDots";
import { ThemeToggle } from "../../components/ThemeToggle";
import {
  ApiError,
  cancelAudit,
  clearProtectedImageCache,
  createAudit,
  getAudit,
  getScanJob,
  retestControl,
  shouldShowSampleLink,
  startScanJob,
} from "../../lib/api";
import type {
  Audit,
  AuditResult,
  AuthCredentials,
  AuthMode,
  ScanJobStatus,
  ScanResponse,
  SectionType,
  VerdictStatus,
} from "../../lib/types";
import styles from "./audit.module.css";

const MAX_BATCH = 30;

function VerdictBadge({ status }: { status: VerdictStatus }) {
  if (status === "works") {
    return (
      <span className={`${styles.badge} ${styles.badgeWorks}`}>
        <IconCheckCircle size={13} /> Works
      </span>
    );
  }
  if (status === "broken") {
    return (
      <span className={`${styles.badge} ${styles.badgeBroken}`}>
        <IconCancel size={13} /> Broken
      </span>
    );
  }
  if (status === "not_found" || status === "missing") {
    return (
      <span className={`${styles.badge} ${styles.badgeNotFound}`}>
        <IconVisibilityOff size={13} /> {status === "missing" ? "Missing" : "Not found"}
      </span>
    );
  }
  return (
    <span className={`${styles.badge} ${styles.badgeUnclear}`}>
      <IconHelp size={13} /> Unclear
    </span>
  );
}

export default function AuditPage() {
  // Credentials remain strictly in React RAM (never localStorage/sessionStorage).
  const [authMode, setAuthMode] = useState<AuthMode>("code");
  const [authValue, setAuthValue] = useState("");
  const [targetUrl, setTargetUrl] = useState("");
  const [section, setSection] = useState<SectionType>("full");
  const [batchOffset, setBatchOffset] = useState(0);
  const [requirements, setRequirements] = useState("");
  const [designFiles, setDesignFiles] = useState<File[]>([]);
  const [analyzeWithAi, setAnalyzeWithAi] = useState(true);

  const [scanJob, setScanJob] = useState<ScanJobStatus | null>(null);
  const [scanResult, setScanResult] = useState<ScanResponse | null>(null);
  const [selectedIds, setSelectedIds] = useState<number[]>([]);
  const [audit, setAudit] = useState<Audit | null>(null);
  const [retestingId, setRetestingId] = useState<number | null>(null);
  const [error, setError] = useState<ApiError | Error | null>(null);
  const [isScanning, setIsScanning] = useState(false);
  const [isAuditing, setIsAuditing] = useState(false);

  const scanTimerRef = useRef<number | null>(null);
  const auditTimerRef = useRef<number | null>(null);

  const auth: AuthCredentials = { mode: authMode, value: authValue };

  useEffect(() => {
    return () => {
      if (scanTimerRef.current !== null) window.clearTimeout(scanTimerRef.current);
      if (auditTimerRef.current !== null) window.clearTimeout(auditTimerRef.current);
      clearProtectedImageCache();
    };
  }, []);

  const stopScanPolling = () => {
    if (scanTimerRef.current !== null) {
      window.clearTimeout(scanTimerRef.current);
      scanTimerRef.current = null;
    }
  };

  const stopAuditPolling = () => {
    if (auditTimerRef.current !== null) {
      window.clearTimeout(auditTimerRef.current);
      auditTimerRef.current = null;
    }
  };

  const handleFilesChange = (files: FileList | null) => {
    if (!files) {
      setDesignFiles([]);
      return;
    }
    setDesignFiles(Array.from(files).slice(0, 5));
  };

  const handleStartScan = async () => {
    stopScanPolling();
    stopAuditPolling();
    setError(null);
    setAudit(null);
    setScanResult(null);
    setSelectedIds([]);

    if (!authValue.trim()) {
      setError(new Error("Enter an access code or your own Gemma 4 API key first."));
      return;
    }
    if (!targetUrl.trim()) {
      setError(new Error("Enter a target HTTP/HTTPS URL to scan."));
      return;
    }
    if (designFiles.length === 0) {
      setError(new Error("Upload at least one design reference image (PNG or JPEG)."));
      return;
    }

    setIsScanning(true);
    try {
      const initial = await startScanJob({
        url: targetUrl.trim(),
        images: designFiles,
        requirements: requirements.trim(),
        section,
        batchOffset,
        auth,
      });
      setScanJob(initial);

      const poll = async (scanId: string) => {
        try {
          const status = await getScanJob(scanId, auth);
          setScanJob(status);
          if (status.state === "done" && status.result) {
            setScanResult(status.result);
            setSelectedIds(status.result.controls.slice(0, MAX_BATCH).map((c) => c.id));
            setIsScanning(false);
            return;
          }
          if (status.state === "failed") {
            setIsScanning(false);
            setError(
              new ApiError(
                422,
                status.error_code ?? "scan_failed",
                status.error ?? "Scan failed."
              )
            );
            return;
          }
          scanTimerRef.current = window.setTimeout(() => void poll(scanId), 800);
        } catch (err) {
          setIsScanning(false);
          setError(err instanceof Error ? err : new Error("Failed while polling scan."));
        }
      };

      scanTimerRef.current = window.setTimeout(() => void poll(initial.scan_id), 600);
    } catch (err) {
      setIsScanning(false);
      setError(err instanceof Error ? err : new Error("Could not start scan."));
    }
  };

  const toggleControlId = (id: number) => {
    setSelectedIds((prev) =>
      prev.includes(id)
        ? prev.filter((item) => item !== id)
        : prev.length < MAX_BATCH
          ? [...prev, id]
          : prev
    );
  };

  const handleStartAudit = async () => {
    if (!scanResult) return;
    if (selectedIds.length === 0) {
      setError(new Error("Select at least one discovered control to test."));
      return;
    }

    stopAuditPolling();
    setError(null);
    setIsAuditing(true);
    try {
      const { audit_id } = await createAudit(
        {
          scan_id: scanResult.scan_id,
          control_ids: selectedIds,
          analyze_with_ai: analyzeWithAi,
        },
        auth
      );

      const poll = async () => {
        try {
          const current = await getAudit(audit_id, auth);
          setAudit(current);
          if (current.state === "done" || current.state === "failed") {
            setIsAuditing(false);
            return;
          }
          auditTimerRef.current = window.setTimeout(() => void poll(), 900);
        } catch (err) {
          setIsAuditing(false);
          setError(err instanceof Error ? err : new Error("Failed while polling audit."));
        }
      };

      auditTimerRef.current = window.setTimeout(() => void poll(), 500);
    } catch (err) {
      setIsAuditing(false);
      setError(err instanceof Error ? err : new Error("Could not start audit."));
    }
  };

  const handleCancelAudit = async () => {
    if (!audit) return;
    stopAuditPolling();
    setError(null);
    try {
      const stopped = await cancelAudit(audit.id, auth);
      setAudit(stopped);
    } catch (err) {
      setError(err instanceof Error ? err : new Error("Could not cancel audit."));
    } finally {
      setIsAuditing(false);
    }
  };

  const handleRetest = async (controlId: number) => {
    if (!audit) return;
    setError(null);
    setRetestingId(controlId);
    try {
      const updated = await retestControl(
        audit.id,
        { control_id: controlId, analyze_with_ai: analyzeWithAi },
        auth
      );
      setAudit(updated);
    } catch (err) {
      setError(err instanceof Error ? err : new Error("Control retest failed."));
    } finally {
      setRetestingId(null);
    }
  };

  const controlNameById = new Map<number, string>(
    (audit?.controls ?? scanResult?.controls ?? []).map((c) => [c.id, c.name])
  );

  const testPct =
    audit && audit.total > 0 ? Math.round((audit.done / audit.total) * 100) : 0;
  const aiPct =
    audit && audit.ai_total > 0 ? Math.round((audit.ai_done / audit.ai_total) * 100) : 0;

  return (
    <div className={styles.page}>
      <div className={styles.shell}>
        <header className={styles.topbar}>
          <Link href="/" className={styles.brandLink}>
            <BrandMark size={26} />
            <span className={styles.brandText}>UI Autopsy</span>
          </Link>
          <div className={styles.topActions}>
            <Link href="/sample" className={styles.navLink}>
              Sample report
            </Link>
            <ThemeToggle className={styles.themeBtn} />
          </div>
        </header>

        <section className={styles.headerBanner}>
          <div>
            <h1 className={styles.pageTitle}>Live Audit Console</h1>
            <p className={styles.subtext}>
              Isolated Chromium control testing paired with separate Google Gemma 4 evidence
              analysis. Deterministic verdicts are never silently overwritten by AI.
            </p>
          </div>
        </section>

        {error && (
          <div className={styles.alertError} role="alert">
            <span>
              <strong>{error instanceof ApiError ? error.code : "error"}:</strong>{" "}
              {error.message}
            </span>
            {shouldShowSampleLink(error) && (
              <Link href="/sample" className={styles.navLink}>
                View offline sample report ↗
              </Link>
            )}
          </div>
        )}

        {/* Three Setup Cards: Target, Design, Scan */}
        <section className={styles.setupGrid} aria-label="Audit setup">
          <div className={styles.card}>
            <div className={styles.cardHeadCoral}>
              <span>01 · Target</span>
              <span>URL + Auth</span>
            </div>
            <div className={styles.cardBody}>
              <label className={styles.field}>
                <span className={styles.label}>Target URL</span>
                <input
                  className={styles.input}
                  type="url"
                  placeholder="https://example.com"
                  value={targetUrl}
                  onChange={(e) => setTargetUrl(e.target.value)}
                />
              </label>

              <div className={styles.twoCol}>
                <label className={styles.field}>
                  <span className={styles.label}>Section</span>
                  <select
                    className={styles.select}
                    value={section}
                    onChange={(e) => setSection(e.target.value as SectionType)}
                  >
                    <option value="full">Full</option>
                    <option value="top">Top</option>
                    <option value="middle">Middle</option>
                    <option value="bottom">Bottom</option>
                  </select>
                </label>

                <label className={styles.field}>
                  <span className={styles.label}>Batch Offset</span>
                  <input
                    className={styles.input}
                    type="number"
                    min={0}
                    value={batchOffset}
                    onChange={(e) => setBatchOffset(Math.max(0, Number(e.target.value) || 0))}
                  />
                </label>
              </div>

              <div className={styles.twoCol}>
                <label className={styles.field}>
                  <span className={styles.label}>Auth Mode</span>
                  <select
                    className={styles.select}
                    value={authMode}
                    onChange={(e) => setAuthMode(e.target.value as AuthMode)}
                  >
                    <option value="code">Access Code</option>
                    <option value="user_key">Own Gemma 4 Key</option>
                  </select>
                </label>

                <label className={styles.field}>
                  <span className={styles.label}>
                    {authMode === "code" ? "Access Code" : "Gemma 4 API Key"}
                  </span>
                  <input
                    className={styles.input}
                    type="password"
                    autoComplete="off"
                    placeholder={authMode === "code" ? "Enter code" : "Held in RAM only"}
                    value={authValue}
                    onChange={(e) => setAuthValue(e.target.value)}
                  />
                </label>
              </div>
              <p className={styles.hint}>
                Credentials stay in page memory only and are never saved to browser storage.
              </p>
            </div>
          </div>

          <div className={styles.card}>
            <div className={styles.cardHeadAmber}>
              <span>02 · Design</span>
              <span>1–5 Images</span>
            </div>
            <div className={styles.cardBody}>
              <label className={styles.field}>
                <span className={styles.label}>Design Reference (PNG / JPEG)</span>
                <input
                  className={styles.input}
                  type="file"
                  accept="image/png,image/jpeg"
                  multiple
                  onChange={(e) => handleFilesChange(e.target.files)}
                />
              </label>
              <p className={styles.hint}>
                {designFiles.length > 0
                  ? `${designFiles.length} file(s): ${designFiles.map((f) => f.name).join(", ")}`
                  : "No files selected yet."}
              </p>

              <label className={styles.field}>
                <span className={styles.label}>Requirements (optional)</span>
                <textarea
                  className={styles.textarea}
                  placeholder="Describe expected interactions or key user flows..."
                  value={requirements}
                  onChange={(e) => setRequirements(e.target.value)}
                />
              </label>
            </div>
          </div>

          <div className={styles.card}>
            <div className={styles.cardHeadCyan}>
              <span>03 · Scan</span>
              <span>Chromium</span>
            </div>
            <div className={styles.cardBody}>
              <p className={styles.hint}>
                Discovers up to {MAX_BATCH} visible interactive controls per batch and captures up
                to 3 viewport slices safely.
              </p>

              <button
                type="button"
                className={styles.btnPrimary}
                disabled={isScanning || isAuditing}
                onClick={handleStartScan}
              >
                {isScanning ? (
                  <>
                    Scanning <LoadingDots />
                  </>
                ) : (
                  "Start scan"
                )}
              </button>

              {scanJob && (
                <div className={styles.progressWrap}>
                  <div className={styles.row} style={{ justifyContent: "space-between" }}>
                    <span className={styles.label}>{scanJob.state}</span>
                    <span className={styles.hint}>{scanJob.progress}%</span>
                  </div>
                  <div className={styles.progressTrack}>
                    <div
                      className={styles.progressFill}
                      style={{ width: `${scanJob.progress}%` }}
                    />
                  </div>
                  <p className={styles.hint}>{scanJob.stage}</p>
                  {scanJob.waiting_for_gemma && (
                    <p className={styles.hint}>
                      Waiting for Gemma 4 <LoadingDots />
                    </p>
                  )}
                </div>
              )}
            </div>
          </div>
        </section>

        {/* Discovered Controls Selection */}
        {scanResult && (
          <section className={styles.panel}>
            <div className={styles.panelHeader}>
              <div>
                <h2 className={styles.sectionTitle}>
                  Discovered Controls ({scanResult.controls.length} of{" "}
                  {scanResult.total_available_controls})
                </h2>
                <p className={styles.hint}>
                  {scanResult.controls_note ?? `Target: ${scanResult.url}`} · Gemma 4 planning:{" "}
                  {scanResult.gemma_available ? "active" : "deterministic fallback"}
                </p>
              </div>
              <div className={styles.row}>
                <label className={styles.row} style={{ cursor: "pointer" }}>
                  <input
                    type="checkbox"
                    checked={analyzeWithAi}
                    onChange={(e) => setAnalyzeWithAi(e.target.checked)}
                  />
                  <span className={styles.label}>Analyze with Gemma 4</span>
                </label>
                <button
                  type="button"
                  className={styles.btn}
                  onClick={() =>
                    setSelectedIds(scanResult.controls.slice(0, MAX_BATCH).map((c) => c.id))
                  }
                >
                  Select all
                </button>
                <button
                  type="button"
                  className={styles.btnPrimary}
                  disabled={isAuditing || selectedIds.length === 0}
                  onClick={handleStartAudit}
                >
                  {isAuditing ? (
                    <>
                      Auditing <LoadingDots />
                    </>
                  ) : (
                    `Run audit (${selectedIds.length})`
                  )}
                </button>
                {isAuditing && (
                  <button type="button" className={styles.btnDanger} onClick={handleCancelAudit}>
                    Cancel audit
                  </button>
                )}
              </div>
            </div>

            {scanResult.warning && (
              <div className={styles.alertWarn} role="status">
                {scanResult.warning}
              </div>
            )}

            {scanResult.controls.length === 0 ? (
              <div className={styles.emptyBox}>
                No visible interactive controls were discovered in this section.
              </div>
            ) : (
              <div className={styles.controlList}>
                {scanResult.controls.map((ctrl) => (
                  <label key={ctrl.id} className={styles.controlRow}>
                    <input
                      type="checkbox"
                      checked={selectedIds.includes(ctrl.id)}
                      onChange={() => toggleControlId(ctrl.id)}
                    />
                    <span className={styles.controlMeta}>#{ctrl.id}</span>
                    <strong>{ctrl.name}</strong>
                    <span className={styles.controlMeta}>
                      [{ctrl.role}] {ctrl.disabled ? "· disabled" : ""}
                    </span>
                  </label>
                ))}
              </div>
            )}
          </section>
        )}

        {/* Audit Progress, Totals & Results */}
        {audit && (
          <section className={styles.panel} aria-label="Audit results">
            <div className={styles.panelHeader}>
              <div>
                <h2 className={styles.sectionTitle}>Audit Results</h2>
                <p className={styles.hint}>
                  {audit.message}
                  {audit.waiting_for_gemma ? " · waiting for Gemma 4..." : ""}
                </p>
              </div>
              <span className={styles.badge}>{audit.state}</span>
            </div>

            {audit.error && <div className={styles.alertWarn}>{audit.error}</div>}

            <div className={styles.splitGrid}>
              <div className={styles.progressWrap}>
                <div className={styles.row} style={{ justifyContent: "space-between" }}>
                  <span className={styles.label}>Control testing</span>
                  <span className={styles.hint}>
                    {audit.done} / {audit.total}
                  </span>
                </div>
                <div className={styles.progressTrack}>
                  <div className={styles.progressFill} style={{ width: `${testPct}%` }} />
                </div>
              </div>
              <div className={styles.progressWrap}>
                <div className={styles.row} style={{ justifyContent: "space-between" }}>
                  <span className={styles.label}>Gemma 4 analysis ({audit.ai_stage || "idle"})</span>
                  <span className={styles.hint}>
                    {audit.ai_done} / {audit.ai_total}
                  </span>
                </div>
                <div className={styles.progressTrack}>
                  <div className={styles.progressFillAi} style={{ width: `${aiPct}%` }} />
                </div>
              </div>
            </div>

            <div className={styles.totalsGrid}>
              <div className={styles.totalBox}>
                <div className={styles.totalNum}>{audit.totals.found}</div>
                <div className={styles.totalLabel}>Found</div>
              </div>
              <div className={styles.totalBox}>
                <div className={styles.totalNum}>{audit.totals.tested}</div>
                <div className={styles.totalLabel}>Tested</div>
              </div>
              <div className={styles.totalBox}>
                <div className={styles.totalNum}>{audit.totals.works}</div>
                <div className={styles.totalLabel}>Works</div>
              </div>
              <div className={styles.totalBox}>
                <div className={styles.totalNum}>{audit.totals.broken}</div>
                <div className={styles.totalLabel}>Broken</div>
              </div>
              <div className={styles.totalBox}>
                <div className={styles.totalNum}>{audit.totals.unclear}</div>
                <div className={styles.totalLabel}>Unclear</div>
              </div>
              <div className={styles.totalBox}>
                <div className={styles.totalNum}>{audit.totals.not_found}</div>
                <div className={styles.totalLabel}>Not found</div>
              </div>
              <div className={styles.totalBox}>
                <div className={styles.totalNum}>{audit.totals.skipped}</div>
                <div className={styles.totalLabel}>Skipped</div>
              </div>
            </div>

            {audit.results.length === 0 ? (
              <div className={styles.emptyBox}>Waiting for first control test result...</div>
            ) : (
              audit.results.map((result: AuditResult) => {
                const name = controlNameById.get(result.control_id) ?? `Control #${result.control_id}`;
                const ai = result.ai_assessment;
                return (
                  <article key={result.control_id} className={styles.resultCard}>
                    <div className={styles.resultHeader}>
                      <div className={styles.row}>
                        <span className={styles.controlMeta}>#{result.control_id}</span>
                        <strong>{name}</strong>
                        <VerdictBadge status={result.deterministic_verdict.status} />
                        {result.needs_review && (
                          <span className={`${styles.badge} ${styles.badgeReview}`}>
                            Needs review
                          </span>
                        )}
                      </div>
                      <div className={styles.row}>
                        <span className={styles.controlMeta}>
                          {result.interaction_type || "none"} · {result.duration_ms}ms · tries:{" "}
                          {result.tries}
                        </span>
                        <button
                          type="button"
                          className={styles.btn}
                          disabled={isAuditing || retestingId === result.control_id}
                          onClick={() => void handleRetest(result.control_id)}
                        >
                          {retestingId === result.control_id ? "Retesting..." : "Re-test"}
                        </button>
                      </div>
                    </div>

                    <div className={styles.splitGrid}>
                      <div className={styles.subCard}>
                        <div className={styles.subCardTitle}>
                          Deterministic Verdict (code · {result.deterministic_verdict.confidence})
                        </div>
                        <p>{result.deterministic_verdict.reason}</p>
                        {result.diffs.length > 0 && (
                          <ul className={styles.diffList}>
                            {result.diffs.map((d, i) => (
                              <li key={i}>{d}</li>
                            ))}
                          </ul>
                        )}
                        {result.deterministic_verdict.limitations.length > 0 && (
                          <p className={styles.hint}>
                            Limitations: {result.deterministic_verdict.limitations.join(" ")}
                          </p>
                        )}
                      </div>

                      <div className={styles.subCard}>
                        <div className={styles.subCardTitle}>
                          Gemma 4 AI Assessment {ai?.model ? `(${ai.model})` : ""}
                        </div>
                        {!ai ? (
                          <p className={styles.hint}>Pending analysis...</p>
                        ) : ai.status === "completed" ? (
                          <>
                            <p>{ai.explanation}</p>
                            {ai.agrees_with_deterministic === false && (
                              <p className={styles.alertWarn}>
                                Disagrees with deterministic verdict (suggested:{" "}
                                {ai.suggested_status ?? "review"}).{" "}
                                {ai.disagreement_reason}
                              </p>
                            )}
                            {ai.potential_issue && (
                              <p className={styles.hint}>
                                <strong>Issue:</strong> {ai.potential_issue}
                              </p>
                            )}
                            {ai.suggested_fix && (
                              <p className={styles.hint}>
                                <strong>Suggested fix:</strong> {ai.suggested_fix}
                              </p>
                            )}
                            {ai.technical_guidance && (
                              <p className={styles.hint}>
                                <strong>Guidance:</strong> {ai.technical_guidance}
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
                    </div>

                    <div className={styles.splitGrid}>
                      <div className={styles.shotFrame}>
                        <span className={styles.label}>Before interaction</span>
                        <AuthImage
                          runId={audit.id}
                          imageName={result.before_image}
                          auth={auth}
                          alt={`Before screenshot for ${name}`}
                          className={styles.shotImg}
                        />
                      </div>
                      <div className={styles.shotFrame}>
                        <span className={styles.label}>After interaction</span>
                        <AuthImage
                          runId={audit.id}
                          imageName={result.after_image}
                          auth={auth}
                          alt={`After screenshot for ${name}`}
                          className={styles.shotImg}
                        />
                      </div>
                    </div>
                  </article>
                );
              })
            )}
          </section>
        )}
      </div>
    </div>
  );
}
