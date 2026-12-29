"use client";

import "@xyflow/react/dist/style.css";

import Link from "next/link";
import {
  MiniMap,
  ReactFlow,
  ReactFlowProvider,
  useNodesState,
  useReactFlow,
  type Node,
} from "@xyflow/react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { AuthImage } from "@/components/AuthImage";
import { LoadingDots } from "@/components/LoadingDots";
import { ThemeToggle } from "@/components/ThemeToggle";
import {
  IconClose,
  IconHourglass,
  IconInfo,
  IconPlay,
  IconRadar,
  IconUpload,
} from "@/components/Icons";
import { AccessModal } from "@/components/workspace/AccessModal";
import {
  SetupDesignNode,
  SetupScanNode,
  SetupTargetNode,
  type SetupDesignData,
  type SetupScanData,
  type SetupTargetData,
} from "@/components/workspace/AuditSetupNodes";
import { BottomInputBar } from "@/components/workspace/BottomInputBar";
import { CanvasControls } from "@/components/workspace/CanvasControls";
import {
  ControlCardNode,
  SnapshotCardNode,
  StatusPill,
  type CardStatus,
  type ControlCardData,
  type SnapshotCardData,
} from "@/components/workspace/ControlCardNode";
import { DetailPanel, type DetailTab } from "@/components/workspace/DetailPanel";
import { DotGridLayer } from "@/components/workspace/DotGridLayer";
import { WorkspaceSidebar, type SidebarTab } from "@/components/workspace/WorkspaceSidebar";
import { WorkspaceTopNav } from "@/components/workspace/WorkspaceTopNav";
import wStyles from "@/components/workspace/workspace.module.css";
import {
  ApiError,
  cancelAudit,
  checkHealth,
  createAudit,
  getAudit,
  getScanJob,
  requestGemmaFix,
  retestControl,
  sendChatMessage,
  shouldShowSampleLink,
  startScanJob,
} from "@/lib/api";
import { buildStandaloneHtmlReport } from "@/lib/ReportExport";
import type {
  Audit,
  AuthCredentials,
  ChatTurn,
  FixMode,
  FixResponse,
  HealthResponse,
  PageSection,
  Result,
  ResultStatus,
  ScanJobStatus,
  ScanResponse,
  Step,
} from "@/lib/types";

type Screen = "new" | "review" | "progress" | "report";
type FilterKey = "all" | ResultStatus;

const HISTORY_STORAGE_KEY = "uiautopsy_history_v1";
const HISTORY_TTL_MS = 60 * 60 * 1000; // Matches backend 1-hour expiry.
const MAX_HISTORY_ENTRIES = 15;

interface SessionHistoryEntry {
  id: string;
  url: string;
  timestamp: string;
  savedAt: number;
  audit: Audit;
  fixCache?: Record<string, FixResponse>;
}

function loadSavedHistory(): SessionHistoryEntry[] {
  if (typeof window === "undefined") return [];
  try {
    const raw = window.localStorage.getItem(HISTORY_STORAGE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    if (!Array.isArray(parsed)) return [];
    const cutoff = Date.now() - HISTORY_TTL_MS;
    return parsed
      .filter((e): e is SessionHistoryEntry => Boolean(e && e.id && e.audit && typeof e.savedAt === "number" && e.savedAt >= cutoff))
      .slice(0, MAX_HISTORY_ENTRIES);
  } catch {
    return [];
  }
}

function persistHistory(entries: SessionHistoryEntry[]) {
  if (typeof window === "undefined") return;
  try {
    const cutoff = Date.now() - HISTORY_TTL_MS;
    const pruned = entries.filter((e) => e.savedAt >= cutoff).slice(0, MAX_HISTORY_ENTRIES);
    window.localStorage.setItem(HISTORY_STORAGE_KEY, JSON.stringify(pruned));
  } catch {
    // Ignore storage quota or private-mode errors safely.
  }
}

const CODE_EXTENSIONS = new Set([
  ".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx",
  ".css", ".scss", ".html", ".htm", ".py",
  ".json", ".md", ".txt", ".vue", ".svelte",
]);

const NODE_TYPES = {
  setupTarget: SetupTargetNode,
  setupDesign: SetupDesignNode,
  setupScan: SetupScanNode,
  controlCard: ControlCardNode,
  snapshotCard: SnapshotCardNode,
};

function computeSetupPositions() {
  return {
    "setup-target": { x: 0, y: 110 },
    "setup-design": { x: 336, y: 110 },
    "setup-scan": { x: 672, y: 110 },
  };
}

function computeGridPositions(
  controlIds: number[],
  missingCount: number,
  hasSnapshot: boolean
): Record<string, { x: number; y: number }> {
  const pos: Record<string, { x: number; y: number }> = {};
  const totalCards = controlIds.length + missingCount;
  const cols =
    totalCards <= 4
      ? 2
      : totalCards <= 9
      ? 3
      : totalCards <= 16
      ? 4
      : totalCards <= 20
      ? 5
      : 6;
  const startX = hasSnapshot ? 336 : 0;
  const startY = 84;
  const colGap = 300;
  const rowGap = 290;

  if (hasSnapshot) {
    pos["page-snapshot"] = { x: 0, y: startY };
  }

  controlIds.forEach((cid, i) => {
    const col = i % cols;
    const row = Math.floor(i / cols);
    pos[`ctrl-${cid}`] = { x: startX + col * colGap, y: startY + row * rowGap };
  });

  for (let m = 0; m < missingCount; m++) {
    const idx = controlIds.length + m;
    const col = idx % cols;
    const row = Math.floor(idx / cols);
    pos[`missing-${m}`] = { x: startX + col * colGap, y: startY + row * rowGap };
  }

  return pos;
}

function AuditWorkspaceInner() {
  const { fitView, getNodes, getNodesBounds, setViewport } = useReactFlow();

  const [sidebarTab, setSidebarTab] = useState<SidebarTab>("canvas");
  const [showMinimap, setShowMinimap] = useState(false);
  const [drawer, setDrawer] = useState<"history" | "settings" | null>(null);
  const [history, setHistory] = useState<SessionHistoryEntry[]>([]);
  const historyLoadedRef = useRef(false);

  // Load persisted audit history after mount (avoids SSR hydration mismatch; never stores passwords).
  useEffect(() => {
    const saved = loadSavedHistory();
    if (saved.length > 0) setHistory(saved);
    historyLoadedRef.current = true;
  }, []);

  useEffect(() => {
    if (!historyLoadedRef.current) return;
    persistHistory(history);
  }, [history]);

  const [screen, setScreen] = useState<Screen>("new");
  // Access code or visitor Gemma key stays in React memory only (never written to localStorage/sessionStorage).
  const [auth, setAuth] = useState<AuthCredentials | null>(null);
  const [showAccessModal, setShowAccessModal] = useState(false);
  const [accessModalError, setAccessModalError] = useState<string | null>(null);
  const [accessModalMode, setAccessModalMode] = useState<"code" | "user_key">("code");
  const pendingActionRef = useRef<
    | { kind: "none" }
    | { kind: "scan"; overrideOffset?: number }
    | { kind: "audit" }
    | { kind: "chat"; retryText?: string; retryIndex?: number }
    | { kind: "fix"; mode: FixMode; targetIds: number[]; overrideNote?: string }
    | { kind: "retest"; controlId: number; expected: string; purpose: string; setupSteps?: Step[] }
  >({ kind: "none" });
  const [url, setUrl] = useState("");
  const [requirements, setRequirements] = useState("");
  const [pageSection, setPageSection] = useState<PageSection>("full");
  const [batchOffset, setBatchOffset] = useState(0);
  const [designFiles, setDesignFiles] = useState<File[]>([]);
  const [designPreviews, setDesignPreviews] = useState<string[]>([]);
  const designPreviewsRef = useRef<string[]>([]);
  designPreviewsRef.current = designPreviews;
  const [permissionChecked, setPermissionChecked] = useState(false);

  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [wakingServer, setWakingServer] = useState(false);
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [errorShowSample, setErrorShowSample] = useState(false);
  const [errorNeedsNewAudit, setErrorNeedsNewAudit] = useState(false);
  const [accessModalNotice, setAccessModalNotice] = useState<string | null>(null);
  const [toastMsg, setToastMsg] = useState<string | null>(null);
  const [copiedKey, setCopiedKey] = useState<string | null>(null);

  const clearError = useCallback(() => {
    setErrorMsg(null);
    setErrorShowSample(false);
    setErrorNeedsNewAudit(false);
  }, []);

  const reportError = useCallback((msg: string, showSample = false, needsNewAudit = false) => {
    setErrorMsg(msg);
    setErrorShowSample(showSample);
    setErrorNeedsNewAudit(needsNewAudit);
  }, []);

  const [scan, setScan] = useState<ScanResponse | null>(null);
  const [scanJob, setScanJob] = useState<ScanJobStatus | null>(null);
  const [scanElapsed, setScanElapsed] = useState(0);
  const [expectedOverrides, setExpectedOverrides] = useState<Record<number, string>>({});
  const [purposeOverrides, setPurposeOverrides] = useState<Record<number, string>>({});
  const [setupStepsOverrides, setSetupStepsOverrides] = useState<Record<number, Step[]>>({});
  const [auditElapsed, setAuditElapsed] = useState(0);
  const [retestingControlId, setRetestingControlId] = useState<number | null>(null);
  const [selectedIds, setSelectedIds] = useState<Set<number>>(new Set());
  const [auditId, setAuditId] = useState<string | null>(null);
  const [audit, setAudit] = useState<Audit | null>(null);
  const [cancelling, setCancelling] = useState(false);
  const [filter, setFilter] = useState<FilterKey>("all");
  const [searchQuery, setSearchQuery] = useState("");
  const [lightboxSrc, setLightboxSrc] = useState<string | null>(null);

  // Active card & right-side detail panel state
  const [panelMode, setPanelMode] = useState<"control" | "missing" | "all_fix" | null>(null);
  const [activeControlId, setActiveControlId] = useState<number | null>(null);
  const [activeMissingLabel, setActiveMissingLabel] = useState<string | null>(null);
  const [detailTab, setDetailTab] = useState<DetailTab>("overview");

  // Bottom Gemma 4 chat + per-control / grouped fix cache
  const [promptNote, setPromptNote] = useState("");
  const [attachedImages, setAttachedImages] = useState<File[]>([]);
  const [attachedCode, setAttachedCode] = useState<File[]>([]);
  const [fixLoadingMap, setFixLoadingMap] = useState<Record<string, boolean>>({});
  const [fixErrorMap, setFixErrorMap] = useState<
    Record<string, { message: string; showSample: boolean }>
  >({});
  const [fixCache, setFixCache] = useState<Record<string, FixResponse>>({});
  const [chatMessages, setChatMessages] = useState<ChatTurn[]>([]);
  const [chatOpen, setChatOpen] = useState(false);
  const [chatBusy, setChatBusy] = useState(false);

  const mobileFileRef = useRef<HTMLInputElement | null>(null);
  const lastLayoutKeyRef = useRef<string>("");
  const canvasWrapRef = useRef<HTMLDivElement | null>(null);
  const glowRef = useRef<HTMLDivElement | null>(null);

  const handleCanvasMouseMove = useCallback((e: React.MouseEvent<HTMLDivElement>) => {
    const el = glowRef.current;
    const wrap = canvasWrapRef.current;
    if (!el || !wrap) return;
    const rect = wrap.getBoundingClientRect();
    el.style.setProperty("--mx", `${e.clientX - rect.left}px`);
    el.style.setProperty("--my", `${e.clientY - rect.top}px`);
    el.classList.add(wStyles.cursorGlowActive);
  }, []);

  const handleCanvasMouseLeave = useCallback(() => {
    glowRef.current?.classList.remove(wStyles.cursorGlowActive);
  }, []);

  const showToast = useCallback((msg: string) => {
    setToastMsg(msg);
    setTimeout(() => {
      setToastMsg((curr) => (curr === msg ? null : curr));
    }, 3200);
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    const slowTimer = setTimeout(() => setWakingServer(true), 2500);
    checkHealth(controller.signal)
      .then((h) => {
        setHealth(h);
        setWakingServer(false);
      })
      .catch(() => {})
      .finally(() => clearTimeout(slowTimer));
    return () => {
      clearTimeout(slowTimer);
      controller.abort();
    };
  }, []);

  useEffect(() => {
    return () => {
      designPreviewsRef.current.forEach((p) => URL.revokeObjectURL(p));
    };
  }, []);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        if (lightboxSrc) setLightboxSrc(null);
        else if (panelMode) {
          setPanelMode(null);
        } else if (drawer) {
          setDrawer(null);
          setSidebarTab("canvas");
        }
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [drawer, lightboxSrc, panelMode]);

  useEffect(() => {
    if (screen !== "progress" || !auditId || !auth) return;
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout> | undefined;

    const poll = async () => {
      try {
        const data = await getAudit({ auth, auditId });
        if (cancelled) return;
        setAudit(data);
        if (data.state === "done" || data.state === "failed") {
          setHistory((prev) => {
            if (prev.some((h) => h.id === data.id)) return prev;
            return [
              {
                id: data.id,
                url: data.url,
                timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
                savedAt: Date.now(),
                audit: data,
              },
              ...prev,
            ];
          });
          setScreen("report");
          return;
        }
      } catch (err) {
        if (cancelled) return;
        if (err instanceof ApiError) {
          if (err.code === "owner_mismatch") {
            reportError(err.message, false, true);
            return;
          }
          reportError(err.message, shouldShowSampleLink(err.code, err.status));
        } else {
          reportError("Could not reach backend while checking progress.");
        }
      }
      if (!cancelled) timer = setTimeout(poll, 1500);
    };

    poll();
    return () => {
      cancelled = true;
      if (timer) clearTimeout(timer);
    };
  }, [screen, auditId, auth, reportError]);

  const controlsList = useMemo(() => {
    if (screen === "new") return [];
    if (audit && audit.controls.length > 0) return audit.controls;
    return scan?.controls || [];
  }, [screen, audit, scan]);

  const missingList = useMemo(() => {
    if (screen === "new") return [];
    if (audit) return audit.missing;
    return scan?.missing || [];
  }, [screen, audit, scan]);

  const plansById = useMemo(() => {
    const map = new Map<number, ScanResponse["plans"][number]>();
    const src = audit?.plans?.length ? audit.plans : scan?.plans || [];
    src.forEach((p) => map.set(p.control_id, p));
    return map;
  }, [audit, scan]);

  const resultsById = useMemo(() => {
    const map = new Map<number, Result>();
    if (audit) audit.results.forEach((r) => map.set(r.control_id, r));
    return map;
  }, [audit]);

  const brokenControlIds = useMemo(() => {
    if (!audit) return [];
    return audit.results.filter((r) => r.status === "broken").map((r) => r.control_id);
  }, [audit]);

  const activeTestingId = useMemo(() => {
    if (screen !== "progress" || !audit) return null;
    const match = audit.message.match(/Testing\s+\d+\s+of\s+\d+:\s*(.+)$/);
    if (match) {
      const name = match[1].trim();
      const ctrl = controlsList.find((c) => c.name === name && !resultsById.has(c.id));
      if (ctrl) return ctrl.id;
    }
    // Keep highlighting the active card even while Gemma 4 retries or between status messages.
    const nextPending = controlsList.find((c) => selectedIds.has(c.id) && !resultsById.has(c.id));
    return nextPending?.id ?? null;
  }, [screen, audit, controlsList, resultsById, selectedIds]);

  const getStatus = useCallback(
    (ctrlId: number): CardStatus => {
      if (retestingControlId === ctrlId) return "testing";
      const res = resultsById.get(ctrlId);
      if (res) return res.status;
      if (activeTestingId === ctrlId) return "testing";
      if (!selectedIds.has(ctrlId)) return "skipped";
      return "waiting";
    },
    [retestingControlId, resultsById, activeTestingId, selectedIds]
  );

  const handleAddDesignFiles = useCallback(
    (files: FileList | null) => {
      clearError();
      if (!files || files.length === 0) return;
      const incoming = Array.from(files);
      const validFiles: File[] = [];
      const validPreviews: string[] = [];
      let totalBytes = designFiles.reduce((acc, f) => acc + f.size, 0);
      const room = Math.max(0, 5 - designFiles.length);
      if (room === 0) {
        reportError("You can upload at most 5 section screenshots.");
        return;
      }
      for (const file of incoming) {
        if (validFiles.length >= room) {
          showToast("Kept the first 5 design screenshots.");
          break;
        }
        if (!["image/png", "image/jpeg"].includes(file.type)) {
          reportError("Please upload PNG or JPEG images only.");
          return;
        }
        if (file.size > 5 * 1024 * 1024) {
          reportError(`${file.name} is larger than 5 MB.`);
          return;
        }
        if (totalBytes + file.size > 15 * 1024 * 1024) {
          reportError("Combined design images must be 15 MB or smaller.");
          return;
        }
        totalBytes += file.size;
        validFiles.push(file);
        validPreviews.push(URL.createObjectURL(file));
      }
      if (validFiles.length > 0) {
        setDesignFiles((prev) => [...prev, ...validFiles]);
        setDesignPreviews((prev) => [...prev, ...validPreviews]);
      }
    },
    [designFiles, clearError, reportError, showToast]
  );

  const handleRemoveDesignFile = useCallback((index: number) => {
    setDesignPreviews((prev) => {
      const target = prev[index];
      if (target) URL.revokeObjectURL(target);
      return prev.filter((_, i) => i !== index);
    });
    setDesignFiles((prev) => prev.filter((_, i) => i !== index));
  }, []);

  useEffect(() => {
    if (!scanJob || (scanJob.state !== "queued" && scanJob.state !== "running")) return;
    const t = setInterval(() => setScanElapsed((s) => s + 1), 1000);
    return () => clearInterval(t);
  }, [scanJob]);

  useEffect(() => {
    if (screen !== "progress" && retestingControlId === null) return;
    if (retestingControlId !== null) setAuditElapsed(0);
    const t = setInterval(() => setAuditElapsed((s) => s + 1), 1000);
    return () => clearInterval(t);
  }, [screen, retestingControlId]);

  useEffect(() => {
    if (!scanJob || (scanJob.state !== "queued" && scanJob.state !== "running") || !auth) return;
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout> | undefined;

    const pollScan = async () => {
      try {
        const st = await getScanJob({ auth, scanId: scanJob.scan_id });
        if (cancelled) return;
        setScanJob(st);
        if (st.state === "done" && st.result) {
          const result = st.result;
          setScan(result);
          setExpectedOverrides({});
          setPurposeOverrides({});
          setAudit(null);
          setAuditId(null);
          setFixCache({});
          setPanelMode(null);
          setActiveControlId(null);
          setActiveMissingLabel(null);
          setFilter("all");
          setSearchQuery("");
          const defaultSelected = new Set<number>();
          result.controls.forEach((ctrl) => {
            const plan = result.plans.find((p) => p.control_id === ctrl.id);
            if (!plan?.risky && !ctrl.disabled) defaultSelected.add(ctrl.id);
          });
          setSelectedIds(defaultSelected);
          setLoading(false);
          setScanJob(null);
          setScreen("review");
          if (result.warning) showToast(result.warning);
          return;
        }
        if (st.state === "failed") {
          const errText = st.error || "Scan failed. Please try again.";
          const maybeQuota = /quota|limit|429|busy|invalid|rejected|api key/i.test(errText);
          reportError(errText, maybeQuota);
          setLoading(false);
          setScanJob(null);
          return;
        }
      } catch (err) {
        if (cancelled) return;
        if (err instanceof ApiError) {
          if (err.code === "owner_mismatch") {
            reportError(err.message, false, true);
          } else {
            const showSample = shouldShowSampleLink(err.code, err.status);
            reportError(err.message, showSample);
            if (err.code === "wrong_code" || err.code === "invalid_key") {
              setAuth(null);
              setAccessModalMode(err.code === "invalid_key" ? "user_key" : "code");
              setAccessModalNotice(null);
              setAccessModalError(err.message);
              pendingActionRef.current = { kind: "scan" };
              setShowAccessModal(true);
            }
          }
        } else {
          reportError("Lost connection while checking scan progress.");
        }
        setLoading(false);
        setScanJob(null);
        return;
      }
      if (!cancelled) timer = setTimeout(pollScan, 600);
    };

    timer = setTimeout(pollScan, 350);
    return () => {
      cancelled = true;
      if (timer) clearTimeout(timer);
    };
  }, [scanJob, auth, showToast, reportError]);

  const executeScan = useCallback(
    async (creds: AuthCredentials, overrideOffset?: number) => {
      clearError();
      setLoading(true);
      setScanElapsed(0);
      const targetOffset = overrideOffset !== undefined ? overrideOffset : batchOffset;
      if (overrideOffset !== undefined) setBatchOffset(overrideOffset);
      try {
        const started = await startScanJob({
          auth: creds,
          url: url.trim(),
          images: designFiles,
          requirements,
          section: pageSection,
          batchOffset: targetOffset,
        });
        setScanJob(started);
      } catch (err) {
        if (err instanceof ApiError) {
          const showSample = shouldShowSampleLink(err.code, err.status);
          reportError(err.message, showSample);
          if (err.code === "wrong_code" || err.code === "invalid_key") {
            setAuth(null);
            setAccessModalMode(err.code === "invalid_key" ? "user_key" : "code");
            setAccessModalError(err.message);
            pendingActionRef.current = { kind: "scan", overrideOffset: targetOffset };
            setShowAccessModal(true);
          }
        } else {
          reportError("Scan failed. Check if the backend is running.");
        }
        setLoading(false);
      }
    },
    [url, designFiles, requirements, pageSection, batchOffset, clearError, reportError]
  );

  const handleScan = useCallback(() => {
    clearError();
    if (!url.trim()) {
      reportError("Paste the URL of the app you want to test.");
      return;
    }
    if (designFiles.length === 0) {
      reportError("Upload 1 to 5 PNG/JPEG design images (max 5 MB each).");
      return;
    }
    if (!permissionChecked) {
      reportError("Tick the permission box before scanning.");
      return;
    }
    if (!auth) {
      pendingActionRef.current = { kind: "scan" };
      setAccessModalError(null);
      setShowAccessModal(true);
      return;
    }
    executeScan(auth);
  }, [url, designFiles.length, permissionChecked, auth, executeScan, clearError, reportError]);

  const handleScanNextBatch = useCallback(() => {
    if (!scan || !scan.has_more_controls) return;
    const nextOffset = (scan.batch_offset || 0) + 30;
    if (!auth) {
      pendingActionRef.current = { kind: "scan", overrideOffset: nextOffset };
      setAccessModalError(null);
      setShowAccessModal(true);
      return;
    }
    executeScan(auth, nextOffset);
  }, [scan, auth, executeScan]);

  const executeStartAudit = useCallback(
    async (creds: AuthCredentials) => {
      if (!scan) return;
      clearError();
      if (selectedIds.size === 0) {
        reportError("Tick at least one control to test.");
        return;
      }
      setLoading(true);
      try {
        const resp = await createAudit({
          auth: creds,
          scanId: scan.scan_id,
          controlIds: Array.from(selectedIds),
          expectedOverrides,
          purposeOverrides,
          setupStepsOverrides,
        });
        setAuditId(resp.audit_id);
        setAuditElapsed(0);
        setCancelling(false);
        const mergedPlans = scan.plans.map((p) => {
          const exp = expectedOverrides[p.control_id];
          const pur = purposeOverrides[p.control_id];
          const customSteps = setupStepsOverrides[p.control_id];
          if (!exp && !pur && customSteps === undefined) return p;
          return {
            ...p,
            expected_change: exp || p.expected_change,
            purpose: pur || p.purpose,
            setup_steps: customSteps !== undefined ? customSteps : p.setup_steps,
          };
        });
        setAudit({
          id: resp.audit_id,
          url: scan.url,
          state: "queued",
          done: 0,
          total: selectedIds.size,
          message: "Starting audit...",
          results: [],
          totals: {
            found: scan.controls.length,
            tested: 0,
            skipped: Math.max(0, scan.controls.length - selectedIds.size),
            works: 0,
            broken: 0,
            unclear: 0,
            missing: scan.missing.length,
          },
          missing: scan.missing,
          controls: scan.controls,
          plans: mergedPlans,
        });
        setFilter("all");
        setScreen("progress");
      } catch (err) {
        if (err instanceof ApiError) {
          if (err.code === "owner_mismatch") {
            reportError(err.message, false, true);
          } else {
            const showSample = shouldShowSampleLink(err.code, err.status);
            reportError(err.message, showSample);
            if (err.code === "wrong_code" || err.code === "invalid_key") {
              setAuth(null);
              setAccessModalMode(err.code === "invalid_key" ? "user_key" : "code");
              setAccessModalNotice(null);
              setAccessModalError(err.message);
              pendingActionRef.current = { kind: "audit" };
              setShowAccessModal(true);
            }
          }
        } else {
          reportError("Could not start the audit.");
        }
      } finally {
        setLoading(false);
      }
    },
    [scan, selectedIds, expectedOverrides, purposeOverrides, setupStepsOverrides, clearError, reportError]
  );

  const handleStartAudit = useCallback(() => {
    if (!scan) return;
    if (selectedIds.size === 0) {
      reportError("Tick at least one control to test.");
      return;
    }
    if (!auth) {
      pendingActionRef.current = { kind: "audit" };
      setAccessModalError(null);
      setShowAccessModal(true);
      return;
    }
    executeStartAudit(auth);
  }, [scan, selectedIds.size, auth, executeStartAudit, reportError]);

  const toggleControl = useCallback((id: number) => {
    setSelectedIds((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }, []);

  const handleSelectCard = useCallback(
    (id: number | null, missingLabel?: string) => {
      if (id === null && missingLabel) {
        setActiveControlId(null);
        setActiveMissingLabel(missingLabel);
        setPanelMode("missing");
        return;
      }
      if (id !== null) {
        setActiveControlId(id);
        setActiveMissingLabel(null);
        setPanelMode("control");
        setDetailTab((prev) => (prev === "fix" ? "fix" : "overview"));
      }
    },
    []
  );

  const handleCopyText = useCallback(
    async (text: string, key: string) => {
      try {
        await navigator.clipboard.writeText(text);
        setCopiedKey(key);
        setTimeout(() => setCopiedKey(null), 2200);
      } catch {
        setErrorMsg("Could not copy automatically. Check clipboard permissions.");
      }
    },
    []
  );

  const handleDownloadReport = useCallback(() => {
    if (!audit) return;
    const html = buildStandaloneHtmlReport(audit);
    const blob = new Blob([html], { type: "text/html;charset=utf-8" });
    const dlUrl = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = dlUrl;
    a.download = `uiautopsy-report-${audit.id.slice(0, 8)}.html`;
    a.click();
    URL.revokeObjectURL(dlUrl);
  }, [audit]);

  const handleRunAgain = useCallback(() => {
    clearError();
    setUrl("");
    setRequirements("");
    setPageSection("full");
    setPermissionChecked(false);
    designPreviewsRef.current.forEach((previewUrl) => URL.revokeObjectURL(previewUrl));
    setDesignFiles([]);
    setDesignPreviews([]);
    setPromptNote("");
    setAttachedImages([]);
    setAttachedCode([]);
    setChatMessages([]);
    setChatOpen(false);
    setScanElapsed(0);
    setAudit(null);
    setAuditId(null);
    setScan(null);
    setScanJob(null);
    setBatchOffset(0);
    setExpectedOverrides({});
    setPurposeOverrides({});
    setSetupStepsOverrides({});
    setSelectedIds(new Set());
    setFilter("all");
    setSearchQuery("");
    setAuditElapsed(0);
    setLoading(false);
    setCancelling(false);
    setRetestingControlId(null);
    setPanelMode(null);
    setActiveControlId(null);
    setActiveMissingLabel(null);
    setFixCache({});
    setFixLoadingMap({});
    setFixErrorMap({});
    setDrawer(null);
    setSidebarTab("canvas");
    setScreen("new");
  }, [clearError]);

  const handleAddAttachments = useCallback(
    (files: FileList | null) => {
      if (!files) return;
      const nextImages: File[] = [];
      const nextCode: File[] = [];
      Array.from(files).forEach((f) => {
        if (["image/png", "image/jpeg"].includes(f.type)) {
          if (f.size <= 5 * 1024 * 1024) nextImages.push(f);
          else showToast(`Skipped ${f.name} (images max 5 MB).`);
        } else {
          const ext = f.name.includes(".") ? f.name.slice(f.name.lastIndexOf(".")).toLowerCase() : "";
          if (!CODE_EXTENSIONS.has(ext)) {
            showToast(`Unsupported file type: ${f.name}`);
          } else if (f.size > 100 * 1024) {
            showToast(`Skipped ${f.name} (code files max 100 KB).`);
          } else {
            nextCode.push(f);
          }
        }
      });
      if (nextImages.length) {
        setAttachedImages((prev) => [...prev, ...nextImages].slice(0, 2));
      }
      if (nextCode.length) {
        setAttachedCode((prev) => [...prev, ...nextCode].slice(0, 3));
      }
    },
    [showToast]
  );

  const runGemmaFixWithAuth = useCallback(
    async (creds: AuthCredentials, mode: FixMode, targetIds: number[], overrideNote?: string) => {
      const noteToSend = (overrideNote ?? promptNote).trim();
      const cacheKey =
        mode === "all_broken"
          ? "all_broken"
          : targetIds.length === 1
          ? `c-${targetIds[0]}`
          : "general";

      setFixErrorMap((prev) => {
        if (!prev[cacheKey]) return prev;
        const next = { ...prev };
        delete next[cacheKey];
        return next;
      });

      if (mode === "all_broken" || mode === "general" || targetIds.length !== 1) {
        setPanelMode("all_fix");
      } else {
        setActiveControlId(targetIds[0]);
        setPanelMode("control");
        setDetailTab("fix");
      }

      setFixLoadingMap((prev) => ({ ...prev, [cacheKey]: true }));
      try {
        const data = await requestGemmaFix({
          auth: creds,
          mode,
          auditId: audit?.id || undefined,
          controlIds: targetIds,
          note: noteToSend,
          images: attachedImages,
          codeFiles: attachedCode,
        });
        setFixCache((prev) => ({ ...prev, [cacheKey]: data }));
        if (audit?.id) {
          setHistory((hist) =>
            hist.map((h) =>
              h.id === audit.id
                ? { ...h, fixCache: { ...(h.fixCache || {}), [cacheKey]: data } }
                : h
            )
          );
        }
        setPromptNote("");
      } catch (err) {
        if (err instanceof ApiError) {
          if (err.code === "owner_mismatch") {
            setFixErrorMap((prev) => {
              const next = { ...prev };
              delete next[cacheKey];
              return next;
            });
            if (mode === "all_broken" || mode === "general" || targetIds.length !== 1) {
              setPanelMode(null);
            }
            reportError(err.message, false, true);
          } else {
            const showSample = shouldShowSampleLink(err.code, err.status);
            setFixErrorMap((prev) => ({
              ...prev,
              [cacheKey]: { message: err.message, showSample },
            }));
            if (err.code === "wrong_code" || err.code === "invalid_key") {
              setAuth(null);
              setAccessModalMode(err.code === "invalid_key" ? "user_key" : "code");
              setAccessModalNotice(null);
              setAccessModalError(err.message);
              pendingActionRef.current = { kind: "fix", mode, targetIds, overrideNote };
              setShowAccessModal(true);
            }
          }
        } else {
          setFixErrorMap((prev) => ({
            ...prev,
            [cacheKey]: { message: "Could not reach Gemma 4 fix endpoint.", showSample: false },
          }));
        }
      } finally {
        setFixLoadingMap((prev) => ({ ...prev, [cacheKey]: false }));
      }
    },
    [promptNote, audit, attachedImages, attachedCode, reportError]
  );

  const runGemmaFix = useCallback(
    (mode: FixMode, targetIds: number[], overrideNote?: string) => {
      if (!auth) {
        pendingActionRef.current = { kind: "fix", mode, targetIds, overrideNote };
        setAccessModalError(null);
        setShowAccessModal(true);
        return;
      }
      runGemmaFixWithAuth(auth, mode, targetIds, overrideNote);
    },
    [auth, runGemmaFixWithAuth]
  );

  const handleCancelAudit = useCallback(async () => {
    if (!auditId || !auth || cancelling) return;
    setCancelling(true);
    try {
      const stopped = await cancelAudit({ auth, auditId });
      setAudit(stopped);
      setSelectedIds(new Set(stopped.results.map((r) => r.control_id)));
      if (stopped.results.length > 0) {
        setHistory((prev) => {
          if (prev.some((h) => h.id === stopped.id)) {
            return prev.map((h) => (h.id === stopped.id ? { ...h, audit: stopped } : h));
          }
          return [
            {
              id: stopped.id,
              url: stopped.url,
              timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
              savedAt: Date.now(),
              audit: stopped,
            },
            ...prev,
          ];
        });
      }
      setScreen("report");
      showToast(
        `Audit cancelled — kept ${stopped.results.length} completed result${stopped.results.length === 1 ? "" : "s"}.`
      );
    } catch (err) {
      reportError(
        err instanceof ApiError ? err.message : "Could not cancel audit right now.",
        err instanceof ApiError ? shouldShowSampleLink(err.code, err.status) : false
      );
    } finally {
      setCancelling(false);
    }
  }, [auditId, auth, cancelling, showToast, reportError]);

  const handleSaveControlInfo = useCallback(
    (controlId: number, expected: string, purpose: string, setupSteps?: Step[]) => {
      setExpectedOverrides((prev) => {
        const next = { ...prev };
        if (expected) next[controlId] = expected;
        else delete next[controlId];
        return next;
      });
      setPurposeOverrides((prev) => {
        const next = { ...prev };
        if (purpose) next[controlId] = purpose;
        else delete next[controlId];
        return next;
      });
      setSetupStepsOverrides((prev) => {
        const next = { ...prev };
        if (setupSteps !== undefined) next[controlId] = setupSteps;
        else delete next[controlId];
        return next;
      });
      showToast(
        expected || purpose || setupSteps !== undefined
          ? `Saved info & setup steps for #${String(controlId).padStart(2, "0")}.`
          : `Reset #${String(controlId).padStart(2, "0")} to scan defaults.`
      );
    },
    [showToast]
  );

  const handleSelectAll = useCallback(() => {
    setSelectedIds(new Set(controlsList.filter((c) => !c.disabled).map((c) => c.id)));
  }, [controlsList]);

  const handleSelectSafe = useCallback(() => {
    const next = new Set<number>();
    controlsList.forEach((ctrl) => {
      const plan = plansById.get(ctrl.id);
      if (!plan?.risky && !ctrl.disabled) next.add(ctrl.id);
    });
    setSelectedIds(next);
  }, [controlsList, plansById]);

  const handleClearAll = useCallback(() => {
    setSelectedIds(new Set());
  }, []);

  const executeRetestControl = useCallback(
    async (
      creds: AuthCredentials,
      controlId: number,
      expected: string,
      purpose: string,
      setupSteps?: Step[]
    ) => {
      if (!audit) return;
      clearError();
      setRetestingControlId(controlId);
      try {
        const updated = await retestControl({
          auth: creds,
          auditId: audit.id,
          controlId,
          purpose: purpose || undefined,
          expectedChange: expected || undefined,
          setupSteps,
        });
        setAudit(updated);
        setSelectedIds((prev) => {
          const next = new Set(prev);
          next.add(controlId);
          return next;
        });
        setHistory((prev) =>
          prev.map((h) => (h.id === updated.id ? { ...h, audit: updated } : h))
        );
        const fresh = updated.results.find((r) => r.control_id === controlId);
        if (fresh) {
          showToast(
            `Re-audited #${String(controlId).padStart(2, "0")}: ${fresh.status.toUpperCase()} (${fresh.decided_by === "code" ? "Code" : "AI"}).`
          );
        } else {
          showToast(`Re-audited #${String(controlId).padStart(2, "0")}.`);
        }
      } catch (err) {
        if (err instanceof ApiError) {
          if (err.code === "owner_mismatch") {
            reportError(err.message, false, true);
          } else {
            const showSample = shouldShowSampleLink(err.code, err.status);
            reportError(err.message, showSample);
            if (err.code === "wrong_code" || err.code === "invalid_key") {
              setAuth(null);
              setAccessModalMode(err.code === "invalid_key" ? "user_key" : "code");
              setAccessModalNotice(null);
              setAccessModalError(err.message);
              pendingActionRef.current = { kind: "retest", controlId, expected, purpose, setupSteps };
              setShowAccessModal(true);
            }
          }
        } else {
          reportError("Could not re-audit this control.");
        }
      } finally {
        setRetestingControlId(null);
      }
    },
    [audit, showToast, clearError, reportError]
  );

  const handleRetestControl = useCallback(
    (controlId: number, expected: string, purpose: string, setupSteps?: Step[]) => {
      if (!audit) return;
      if (!auth) {
        pendingActionRef.current = { kind: "retest", controlId, expected, purpose, setupSteps };
        setAccessModalError(null);
        setShowAccessModal(true);
        return;
      }
      executeRetestControl(auth, controlId, expected, purpose, setupSteps);
    },
    [audit, auth, executeRetestControl]
  );

  const executeChatSubmit = useCallback(
    async (
      creds: AuthCredentials,
      options?: { retryText?: string; retryIndex?: number }
    ) => {
      const isRetry = Boolean(options?.retryText);
      const text = isRetry
        ? (options?.retryText || "").trim()
        : promptNote.trim() ||
          (attachedImages.length || attachedCode.length
            ? "Please inspect the attached files and explain what to check or fix."
            : "");
      if (!text) return;

      setChatOpen(true);
      const baseHistory =
        isRetry && options?.retryIndex !== undefined
          ? chatMessages.filter((_, idx) => idx !== options.retryIndex)
          : [...chatMessages, { role: "user" as const, text }];
      const priorClean = (
        isRetry && options?.retryIndex !== undefined
          ? baseHistory.slice(0, Math.max(0, options.retryIndex - 1))
          : chatMessages
      ).filter((m) => !m.error);

      setChatMessages(baseHistory);
      if (!isRetry) setPromptNote("");
      setChatBusy(true);

      try {
        const resp = await sendChatMessage({
          auth: creds,
          message: text,
          history: priorClean,
          auditId: audit?.id || undefined,
          scanId: scan?.scan_id || undefined,
          selectedControlId: activeControlId,
          images: attachedImages,
          codeFiles: attachedCode,
        });
        setChatMessages([
          ...baseHistory,
          { role: "assistant", text: resp.reply, model: resp.model },
        ]);
      } catch (err) {
        if (err instanceof ApiError) {
          const showSample = shouldShowSampleLink(err.code, err.status);
          setChatMessages([
            ...baseHistory,
            {
              role: "assistant",
              text: err.message,
              error: true,
              showSampleLink: showSample,
              retryText: text,
            },
          ]);
          if (err.code === "owner_mismatch") {
            reportError(err.message, false, true);
          } else if (err.code === "wrong_code" || err.code === "invalid_key") {
            setAuth(null);
            setAccessModalMode(err.code === "invalid_key" ? "user_key" : "code");
            setAccessModalNotice(null);
            setAccessModalError(err.message);
            pendingActionRef.current = {
              kind: "chat",
              retryText: text,
              retryIndex: baseHistory.length,
            };
            setShowAccessModal(true);
          }
        } else {
          setChatMessages([
            ...baseHistory,
            {
              role: "assistant",
              text: "Could not reach Gemma 4 chat endpoint.",
              error: true,
              retryText: text,
            },
          ]);
        }
      } finally {
        setChatBusy(false);
      }
    },
    [promptNote, attachedImages, attachedCode, chatMessages, audit, scan, activeControlId]
  );

  const handleChatSubmit = useCallback(() => {
    const text = promptNote.trim() || (attachedImages.length || attachedCode.length ? "Please inspect the attached files and explain what to check or fix." : "");
    if (!text) return;
    if (!auth) {
      pendingActionRef.current = { kind: "chat" };
      setAccessModalError(null);
      setShowAccessModal(true);
      return;
    }
    executeChatSubmit(auth);
  }, [promptNote, attachedImages.length, attachedCode.length, auth, executeChatSubmit]);

  const handleRetryChat = useCallback(
    (errorIndex: number) => {
      if (chatBusy) return;
      const errMsg = chatMessages[errorIndex];
      let retryText = errMsg?.retryText?.trim() || "";
      if (!retryText) {
        for (let i = errorIndex - 1; i >= 0; i--) {
          if (chatMessages[i].role === "user") {
            retryText = chatMessages[i].text.trim();
            break;
          }
        }
      }
      if (!retryText) return;
      if (!auth) {
        pendingActionRef.current = { kind: "chat", retryText, retryIndex: errorIndex };
        setAccessModalError(null);
        setShowAccessModal(true);
        return;
      }
      executeChatSubmit(auth, { retryText, retryIndex: errorIndex });
    },
    [chatBusy, chatMessages, auth, executeChatSubmit]
  );

  const handleAuthConfirm = useCallback(
    (creds: AuthCredentials) => {
      const pending = pendingActionRef.current;
      pendingActionRef.current = { kind: "none" };
      const credsChanged = !auth || auth.mode !== creds.mode || auth.value !== creds.value;
      setAuth(creds);
      setAccessModalMode(creds.mode);
      setAccessModalError(null);
      setAccessModalNotice(null);
      setShowAccessModal(false);
      clearError();

      if (pending.kind === "none") {
        if ((scan || audit) && credsChanged) {
          handleRunAgain();
          showToast("Access updated — started a fresh New Audit page. Previous finished audits stay in History.");
        } else {
          showToast(creds.mode === "code" ? "Access code saved in memory." : "API key saved in memory.");
        }
        return;
      }

      if (pending.kind === "scan") executeScan(creds, pending.overrideOffset);
      else if (pending.kind === "audit") executeStartAudit(creds);
      else if (pending.kind === "chat") {
        executeChatSubmit(
          creds,
          pending.retryText
            ? { retryText: pending.retryText, retryIndex: pending.retryIndex }
            : undefined
        );
      }
      else if (pending.kind === "fix") runGemmaFixWithAuth(creds, pending.mode, pending.targetIds, pending.overrideNote);
      else if (pending.kind === "retest") executeRetestControl(creds, pending.controlId, pending.expected, pending.purpose, pending.setupSteps);
    },
    [auth, scan, audit, clearError, handleRunAgain, showToast, executeScan, executeStartAudit, executeChatSubmit, runGemmaFixWithAuth, executeRetestControl]
  );

  const fitSafeView = useCallback(
    (opts?: { targetScreen?: Screen; panelOpen?: boolean; showStrip?: boolean; duration?: number }) => {
      const wrap = canvasWrapRef.current;
      if (!wrap) {
        fitView({ padding: 0.24, maxZoom: 0.92, duration: opts?.duration ?? 220 });
        return;
      }
      const allNodes = getNodes();
      if (allNodes.length === 0) return;
      const bounds = getNodesBounds(allNodes);
      const viewW = wrap.clientWidth;
      const viewH = wrap.clientHeight;
      if (viewW <= 0 || viewH <= 0 || bounds.width <= 0 || bounds.height <= 0) return;

      const curScreen = opts?.targetScreen ?? screen;
      const isPanelOpen = opts?.panelOpen ?? Boolean(panelMode);
      const hasStrip =
        opts?.showStrip ?? (curScreen === "progress" || (curScreen === "report" && retestingControlId !== null));

      const topEl = wrap.querySelector(`[data-top-overlay="true"]`) as HTMLElement | null;
      const measuredTop = topEl
        ? Math.ceil(topEl.getBoundingClientRect().height) + 26
        : curScreen === "new"
        ? 28
        : hasStrip
        ? 124
        : 76;

      const bottomEl = wrap.parentElement?.querySelector(`[data-bottom-dock="true"]`) as HTMLElement | null;
      const bottomSafe = bottomEl
        ? Math.ceil(bottomEl.getBoundingClientRect().height) + 30
        : curScreen === "new"
        ? 132
        : 152;
      const leftSafe = 74;
      const rightSafe = isPanelOpen ? 426 : 28;
      const availW = Math.max(180, viewW - leftSafe - rightSafe);
      const availH = Math.max(180, viewH - measuredTop - bottomSafe);

      const zoom = Math.max(0.25, Math.min(0.92, availW / bounds.width, availH / bounds.height));
      const x = leftSafe + (availW - bounds.width * zoom) / 2 - bounds.x * zoom;
      const y = measuredTop + (availH - bounds.height * zoom) / 2 - bounds.y * zoom;

      setViewport({ x, y, zoom }, { duration: opts?.duration ?? 220 });
    },
    [fitView, getNodes, getNodesBounds, setViewport, screen, panelMode, retestingControlId]
  );

  // Re-frame the canvas neatly when DetailPanel opens/closes or the progress strip appears/disappears.
  const isPanelOpenNow = Boolean(panelMode);
  const hasProgressStripNow =
    screen === "progress" || (screen === "report" && retestingControlId !== null);
  const prevLayoutRef = useRef({ panel: false, strip: false, screen: "new" as Screen });
  useEffect(() => {
    const prev = prevLayoutRef.current;
    if (
      prev.panel !== isPanelOpenNow ||
      prev.strip !== hasProgressStripNow ||
      prev.screen !== screen
    ) {
      prevLayoutRef.current = {
        panel: isPanelOpenNow,
        strip: hasProgressStripNow,
        screen,
      };
      const t = setTimeout(
        () =>
          fitSafeView({
            targetScreen: screen,
            panelOpen: isPanelOpenNow,
            showStrip: hasProgressStripNow,
            duration: 200,
          }),
        90
      );
      return () => clearTimeout(t);
    }
  }, [isPanelOpenNow, hasProgressStripNow, screen, fitSafeView]);

  // Keep canvas framed between top overlay, DetailPanel, and bottom dock on window resize.
  useEffect(() => {
    let timer: ReturnType<typeof setTimeout> | undefined;
    const onResize = () => {
      if (window.innerWidth <= 768) return;
      if (timer) clearTimeout(timer);
      timer = setTimeout(() => fitSafeView({ duration: 120 }), 140);
    };
    window.addEventListener("resize", onResize);
    return () => {
      if (timer) clearTimeout(timer);
      window.removeEventListener("resize", onResize);
    };
  }, [fitSafeView]);

  const handleSidebarSelect = useCallback(
    (tab: SidebarTab) => {
      setSidebarTab(tab);
      if (tab === "history") {
        setDrawer((prev) => (prev === "history" ? null : "history"));
        return;
      }
      if (tab === "settings") {
        setDrawer((prev) => (prev === "settings" ? null : "settings"));
        return;
      }
      setDrawer(null);
      if (tab === "new") {
        handleRunAgain();
      } else if (tab === "canvas") {
        setTimeout(() => fitSafeView({ duration: 220 }), 30);
      } else if (tab === "results") {
        if (audit) {
          setScreen(audit.state === "running" || audit.state === "queued" ? "progress" : "report");
          setTimeout(() => fitSafeView({ duration: 220 }), 30);
        } else if (scan) {
          setScreen("review");
          setTimeout(() => fitSafeView({ duration: 220 }), 30);
        } else {
          showToast("Run a scan first to see control cards.");
        }
      }
    },
    [audit, scan, handleRunAgain, fitSafeView, showToast]
  );

  const normalizedQuery = searchQuery.trim().toLowerCase();
  const isFiltering = filter !== "all" || normalizedQuery.length > 0;

  const doesControlMatch = useCallback(
    (ctrlId: number, name: string) => {
      const st = getStatus(ctrlId);
      const statusOk =
        filter === "all" ||
        st === filter ||
        (filter === "unclear" && st === "unclear") ||
        (filter === "works" && st === "works") ||
        (filter === "broken" && st === "broken");
      const nameOk = !normalizedQuery || name.toLowerCase().includes(normalizedQuery);
      return statusOk && nameOk;
    },
    [filter, normalizedQuery, getStatus]
  );

  const [nodes, setNodes, onNodesChange] = useNodesState<Node>([]);

  // Sync nodes smoothly while preserving dragged coordinates inside each screen!
  useEffect(() => {
    const layoutKey =
      screen === "new"
        ? "setup"
        : `grid-v2:${scan?.scan_id || audit?.id || "none"}:${controlsList.length}:${missingList.length}`;
    const shouldResetPositions = layoutKey !== lastLayoutKeyRef.current;
    if (shouldResetPositions) lastLayoutKeyRef.current = layoutKey;

    setNodes((prev) => {
      const posMap = new Map<string, { x: number; y: number }>();
      if (!shouldResetPositions) {
        prev.forEach((n) => posMap.set(n.id, n.position));
      }

      if (screen === "new") {
        const defaults = computeSetupPositions();
        return [
          {
            id: "setup-target",
            type: "setupTarget",
            dragHandle: ".setup-drag-handle",
            position: posMap.get("setup-target") || defaults["setup-target"],
            data: {
              url,
              requirements,
              section: pageSection,
              batchOffset,
              onUrlChange: (val) => {
                setUrl(val);
                setBatchOffset(0);
              },
              onRequirementsChange: setRequirements,
              onSectionChange: (sec) => {
                setPageSection(sec);
                setBatchOffset(0);
              },
              onBatchOffsetChange: setBatchOffset,
            } satisfies SetupTargetData,
          },
          {
            id: "setup-design",
            type: "setupDesign",
            dragHandle: ".setup-drag-handle",
            position: posMap.get("setup-design") || defaults["setup-design"],
            data: {
              designFiles,
              designPreviews,
              onAddFiles: handleAddDesignFiles,
              onRemoveFile: handleRemoveDesignFile,
            } satisfies SetupDesignData,
          },
          {
            id: "setup-scan",
            type: "setupScan",
            dragHandle: ".setup-drag-handle",
            position: posMap.get("setup-scan") || defaults["setup-scan"],
            data: {
              permissionChecked,
              loading,
              gemmaModel: health?.gemma_model || "gemma-4-26b-a4b-it",
              browserReady: Boolean(health?.browser_ready),
              errorMsg,
              showSampleLink: errorShowSample,
              onPermissionChange: setPermissionChecked,
              onScan: handleScan,
            } satisfies SetupScanData,
          },
        ];
      }

      const hasSnap = Boolean(scan?.screenshot_image && scan?.scan_id);
      const defaults = computeGridPositions(
        controlsList.map((c) => c.id),
        missingList.length,
        hasSnap
      );
      const next: Node[] = [];

      if (hasSnap && scan && scan.screenshot_image) {
        next.push({
          id: "page-snapshot",
          type: "snapshotCard",
          position: posMap.get("page-snapshot") || defaults["page-snapshot"],
          data: {
            auth,
            scanId: scan.scan_id,
            imageName: scan.screenshot_image,
            slices: scan.slice_images,
            count: controlsList.length,
            omitted: scan.omitted_controls,
            totalAvailable: scan.total_available_controls,
            batchOffset: scan.batch_offset,
            pageTitle: scan.page_title,
            onEnlarge: setLightboxSrc,
          } satisfies SnapshotCardData,
        });
      }

      controlsList.forEach((ctrl) => {
        const match = doesControlMatch(ctrl.id, ctrl.name);
        next.push({
          id: `ctrl-${ctrl.id}`,
          type: "controlCard",
          position: posMap.get(`ctrl-${ctrl.id}`) || defaults[`ctrl-${ctrl.id}`],
          data: {
            kind: "control",
            control: ctrl,
            plan: plansById.get(ctrl.id),
            result: resultsById.get(ctrl.id),
            hasCustomExpected: Boolean(expectedOverrides[ctrl.id] || purposeOverrides[ctrl.id]),
            status: getStatus(ctrl.id),
            checked: selectedIds.has(ctrl.id),
            canToggle: screen === "review" || (screen === "report" && Boolean(scan)),
            selected: panelMode === "control" && activeControlId === ctrl.id,
            highlighted: isFiltering && match,
            dimmed: isFiltering && !match,
            auth,
            auditId: audit?.id || null,
            onToggleCheck: toggleControl,
            onSelect: handleSelectCard,
          } satisfies ControlCardData,
        });
      });

      missingList.forEach((label, idx) => {
        const match =
          (filter === "all" || filter === "missing") &&
          (!normalizedQuery || label.toLowerCase().includes(normalizedQuery));
        next.push({
          id: `missing-${idx}`,
          type: "controlCard",
          position: posMap.get(`missing-${idx}`) || defaults[`missing-${idx}`],
          data: {
            kind: "missing",
            missingLabel: label,
            status: "missing",
            checked: false,
            canToggle: false,
            selected: panelMode === "missing" && activeMissingLabel === label,
            highlighted: isFiltering && match,
            dimmed: isFiltering && !match,
            auth,
            auditId: null,
            onToggleCheck: () => {},
            onSelect: handleSelectCard,
          } satisfies ControlCardData,
        });
      });

      return next;
    });

    if (shouldResetPositions) {
      setTimeout(() => fitSafeView({ targetScreen: screen, duration: 220 }), 80);
    }
  }, [
    screen,
    url,
    auth,
    requirements,
    pageSection,
    batchOffset,
    designFiles,
    designPreviews,
    permissionChecked,
    loading,
    health,
    errorMsg,
    errorShowSample,
    handleAddDesignFiles,
    handleRemoveDesignFile,
    handleScan,
    scan,
    audit,
    controlsList,
    missingList,
    plansById,
    resultsById,
    getStatus,
    selectedIds,
    expectedOverrides,
    purposeOverrides,
    panelMode,
    activeControlId,
    activeMissingLabel,
    filter,
    normalizedQuery,
    isFiltering,
    doesControlMatch,
    toggleControl,
    handleSelectCard,
    setNodes,
    fitSafeView,
  ]);

  const handleTidy = useCallback(() => {
    if (screen === "new") {
      const defaults = computeSetupPositions();
      setNodes((prev) => prev.map((n) => ({ ...n, position: defaults[n.id as keyof typeof defaults] || n.position })));
    } else {
      const hasSnap = Boolean(scan?.screenshot_image && scan?.scan_id);
      const defaults = computeGridPositions(
        controlsList.map((c) => c.id),
        missingList.length,
        hasSnap
      );
      setNodes((prev) => prev.map((n) => ({ ...n, position: defaults[n.id] || n.position })));
    }
    setTimeout(() => fitSafeView({ targetScreen: screen, duration: 220 }), 50);
  }, [screen, scan, controlsList, missingList.length, setNodes, fitSafeView]);

  const activeControl = useMemo(
    () => controlsList.find((c) => c.id === activeControlId) || null,
    [controlsList, activeControlId]
  );

  const selectedLabel =
    panelMode === "control" && activeControl
      ? activeControl.name
      : panelMode === "missing" && activeMissingLabel
      ? activeMissingLabel
      : null;

  const pct = audit && audit.total > 0 ? Math.min(100, Math.round((audit.done / audit.total) * 100)) : 0;

  const navStatus: { label: string; kind: "ready" | "running" | "done" | "error" } =
    wakingServer && !health
      ? { label: "Waking server...", kind: "running" }
      : retestingControlId !== null
      ? { label: `Re-auditing #${String(retestingControlId).padStart(2, "0")}`, kind: "running" }
      : scanJob && (scanJob.state === "running" || scanJob.state === "queued")
      ? { label: scanJob.waiting_for_gemma ? "Waiting for Gemma" : `Scanning ${scanJob.progress}%`, kind: "running" }
      : loading && screen === "new"
      ? { label: "Scanning...", kind: "running" }
      : screen === "progress" && audit
      ? { label: audit.waiting_for_gemma ? "Waiting for Gemma" : `Testing ${audit.done}/${audit.total}`, kind: "running" }
      : screen === "report" && audit
      ? audit.state === "failed"
        ? { label: "Failed", kind: "error" }
        : { label: "Done", kind: "done" }
      : health?.browser_ready
      ? { label: "Ready", kind: "ready" }
      : { label: "Connecting...", kind: "running" };

  const activeFixKey =
    panelMode === "all_fix"
      ? "all_broken"
      : activeControlId !== null
      ? `c-${activeControlId}`
      : null;

  const activeFixData =
    panelMode === "all_fix"
      ? fixCache["all_broken"] || fixCache["general"] || null
      : activeControlId !== null
      ? fixCache[`c-${activeControlId}`] || null
      : null;

  const activeFixLoading = activeFixKey ? Boolean(fixLoadingMap[activeFixKey]) : false;
  const activeFixError = activeFixKey ? fixErrorMap[activeFixKey]?.message || null : null;
  const activeFixErrorShowSample = activeFixKey
    ? Boolean(fixErrorMap[activeFixKey]?.showSample)
    : false;

  const fixSelectedCount =
    activeControlId !== null ? 1 : screen === "review" ? selectedIds.size : selectedIds.size;

  const minimapColor = (node: Node) => {
    if (node.type === "setupDesign" || node.type === "snapshotCard") return "#7CB5C8";
    if (node.type === "setupScan") return "#5A4AE3";
    if (node.type === "controlCard") {
      const st = (node.data as ControlCardData).status;
      if (st === "broken") return "#D45D47";
      if (st === "works") return "#7CB5C8";
      if (st === "unclear" || st === "testing") return "#E9B63B";
      return "#52524C";
    }
    return "#E9B63B";
  };

  return (
    <div className={wStyles.workspace}>
      <WorkspaceTopNav
        targetUrl={url}
        onUrlChange={(val) => {
          setUrl(val);
          setBatchOffset(0);
        }}
        onUrlEnter={() => {
          if (screen === "new") handleScan();
          else showToast("Updated URL — click + (New audit) in the sidebar to scan the new page.");
        }}
        statusLabel={navStatus.label}
        statusKind={navStatus.kind}
        canExport={Boolean(audit && audit.state === "done")}
        onExport={handleDownloadReport}
        onDoneClick={handleRunAgain}
      />

      <div className={wStyles.bodyRow}>
        <WorkspaceSidebar active={sidebarTab} historyCount={history.length} onSelect={handleSidebarSelect} />

        <div className={wStyles.canvasStage}>
          {/* Banners */}
          {wakingServer && !health && (
            <div className={`${wStyles.floatingBanner} ${panelMode ? wStyles.floatingBannerPanelOpen : ""}`} role="status">
              <IconInfo size={14} />
              <span>
                Waking the server
                <LoadingDots /> Free hosts may take up to a minute to start.
              </span>
            </div>
          )}

          {errorMsg && screen !== "new" && !showAccessModal && (
            <div className={`${wStyles.floatingBanner} ${wStyles.bannerError} ${panelMode ? wStyles.floatingBannerPanelOpen : ""}`} role="alert">
              <IconInfo size={14} />
              <span style={{ flex: 1, minWidth: 160 }}>{errorMsg}</span>
              {errorNeedsNewAudit && (
                <button
                  type="button"
                  className={`${wStyles.navBtn} ${wStyles.navBtnAmber}`}
                  onClick={handleRunAgain}
                >
                  Start new audit
                </button>
              )}
              {errorShowSample && (
                <Link href="/sample" className={wStyles.bannerLink}>
                  View sample report →
                </Link>
              )}
              <button type="button" className={wStyles.chipClose} onClick={clearError} aria-label="Dismiss error" style={{ flexShrink: 0 }}>
                <IconClose size={13} />
              </button>
            </div>
          )}

          {toastMsg && !errorMsg && (
            <div className={`${wStyles.floatingBanner} ${panelMode ? wStyles.floatingBannerPanelOpen : ""}`} role="status">
              <IconInfo size={14} />
              <span>{toastMsg}</span>
            </div>
          )}

          {/* DESKTOP INFINITE DOT-GRID CANVAS */}
          <div
            ref={canvasWrapRef}
            className={wStyles.desktopCanvasWrap}
            style={{ width: "100%", height: "100%" }}
            onMouseMove={handleCanvasMouseMove}
            onMouseLeave={handleCanvasMouseLeave}
          >
            {screen !== "new" && (
              <div
                data-top-overlay="true"
                className={`${wStyles.topOverlayBar} ${panelMode ? wStyles.topOverlayBarPanelOpen : ""}`}
              >
                <div className={wStyles.topOverlayRow}>
                  <div className={wStyles.topOverlayGroup}>
                    <input
                      type="search"
                      className={wStyles.searchInput}
                      value={searchQuery}
                      onChange={(e) => setSearchQuery(e.target.value)}
                      placeholder="Search controls..."
                      aria-label="Search controls by name"
                    />
                    {(["all", "works", "broken", "unclear", "missing"] as FilterKey[]).map((key) => {
                      const label =
                        key === "all"
                          ? `All (${controlsList.length + missingList.length})`
                          : key === "works"
                          ? `Works (${audit?.totals.works ?? 0})`
                          : key === "broken"
                          ? `Broken (${audit?.totals.broken ?? 0})`
                          : key === "unclear"
                          ? `Unclear (${audit?.totals.unclear ?? 0})`
                          : `Not found (${missingList.length})`;
                      return (
                        <button
                          key={key}
                          type="button"
                          className={`${wStyles.filterChip} ${filter === key ? wStyles.filterChipActive : ""}`}
                          onClick={() => setFilter(key)}
                        >
                          {label}
                        </button>
                      );
                    })}
                  </div>

                  {screen === "review" && (
                    <div className={wStyles.nextStepBar}>
                      <span className={wStyles.nextStepText}>
                        <span className={wStyles.nextStepBadge}>STEP 2</span>
                        <span>Select ({selectedIds.size}/{controlsList.length})</span>
                      </span>
                      <div className={wStyles.bulkBtns} role="group" aria-label="Bulk selection">
                        <button type="button" className={wStyles.bulkBtn} onClick={handleSelectAll}>
                          All
                        </button>
                        <button type="button" className={wStyles.bulkBtn} onClick={handleSelectSafe}>
                          Safe only
                        </button>
                        <button type="button" className={wStyles.bulkBtn} onClick={handleClearAll}>
                          Deselect all
                        </button>
                      </div>
                      {scan?.has_more_controls && (
                        <button
                          type="button"
                          className={wStyles.navBtn}
                          disabled={loading}
                          onClick={handleScanNextBatch}
                        >
                          <IconRadar size={12} />
                          Next 30 ({(scan.batch_offset || 0) + 31}–{Math.min((scan.batch_offset || 0) + 60, scan.total_available_controls || (scan.batch_offset || 0) + 60)})
                        </button>
                      )}
                      <button
                        type="button"
                        className={`${wStyles.navBtn} ${wStyles.navBtnAmber}`}
                        disabled={loading || selectedIds.size === 0}
                        onClick={handleStartAudit}
                      >
                        <IconPlay size={13} />
                        {loading ? "Starting..." : `Start audit (${selectedIds.size})`}
                      </button>
                    </div>
                  )}

                  {screen === "report" && audit && (
                    <div className={wStyles.nextStepBar} style={{ background: "var(--surface-container-low)", borderColor: "var(--outline-variant)" }}>
                      <span className={wStyles.passSummary}>
                        {audit.totals.works} of {audit.totals.tested} tested controls passed
                      </span>
                      {scan && (
                        <>
                          <div className={wStyles.bulkBtns} role="group" aria-label="Select controls for another audit">
                            <button type="button" className={wStyles.bulkBtn} onClick={handleSelectAll}>
                              All
                            </button>
                            <button type="button" className={wStyles.bulkBtn} onClick={handleSelectSafe}>
                              Safe only
                            </button>
                            <button type="button" className={wStyles.bulkBtn} onClick={handleClearAll}>
                              Deselect all
                            </button>
                          </div>
                          {scan.has_more_controls && (scan.batch_offset || 0) + 30 < (scan.total_available_controls || Infinity) && (
                            <button
                              type="button"
                              className={wStyles.navBtn}
                              disabled={loading || retestingControlId !== null}
                              onClick={handleScanNextBatch}
                            >
                              <IconRadar size={12} />
                              Next 30 ({(scan.batch_offset || 0) + 31}–{Math.min((scan.batch_offset || 0) + 60, scan.total_available_controls || (scan.batch_offset || 0) + 60)})
                            </button>
                          )}
                          <button
                            type="button"
                            className={`${wStyles.navBtn} ${wStyles.navBtnAmber}`}
                            disabled={loading || retestingControlId !== null || selectedIds.size === 0}
                            onClick={handleStartAudit}
                          >
                            <IconPlay size={13} />
                            {loading ? "Starting..." : `Start audit (${selectedIds.size})`}
                          </button>
                        </>
                      )}
                    </div>
                  )}
                </div>

                {/* Single compact docked progress strip (never overlaps cards or DetailPanel) */}
                {screen === "progress" && audit && (
                  <div className={wStyles.progressStrip} role="status" aria-label="Audit progress loader">
                    <span className={wStyles.progressStripMsg}>
                      <IconHourglass size={13} />
                      <span className={wStyles.progressStripText}>
                        {cancelling
                          ? "Cancelling audit"
                          : audit.waiting_for_gemma
                          ? "Waiting for Gemma 4"
                          : audit.message.replace(/\.{3}$/, "")}
                        <LoadingDots />
                      </span>
                    </span>
                    <div
                      className={wStyles.progressStripTrack}
                      role="progressbar"
                      aria-valuenow={pct}
                      aria-valuemin={0}
                      aria-valuemax={100}
                    >
                      <div className={wStyles.progressStripFill} style={{ width: `${pct}%` }} />
                    </div>
                    <span className={wStyles.progressStripMeta}>
                      <strong>{pct}%</strong>
                      <span>· {audit.done}/{audit.total}</span>
                      <span>· {auditElapsed}s</span>
                    </span>
                    <button
                      type="button"
                      className={wStyles.cancelAuditBtn}
                      disabled={cancelling}
                      onClick={handleCancelAudit}
                    >
                      <IconClose size={11} />
                      {cancelling ? (
                        <>
                          Cancelling
                          <LoadingDots />
                        </>
                      ) : (
                        "Cancel"
                      )}
                    </button>
                  </div>
                )}

                {screen === "report" && retestingControlId !== null && (
                  <div className={wStyles.progressStrip} role="status" aria-label="Re-audit progress loader">
                    <span className={wStyles.progressStripMsg}>
                      <IconHourglass size={13} />
                      <span className={wStyles.progressStripText}>
                        Re-auditing #{String(retestingControlId).padStart(2, "0")}:{" "}
                        {controlsList.find((c) => c.id === retestingControlId)?.name || "Control"}
                        <LoadingDots />
                      </span>
                    </span>
                    <div className={wStyles.progressStripTrack} role="progressbar" aria-label="Re-audit running">
                      <div className={`${wStyles.progressStripFill} ${wStyles.progressStripIndeterminate}`} />
                    </div>
                    <span className={wStyles.progressStripMeta}>
                      <strong>#{String(retestingControlId).padStart(2, "0")}</strong>
                      <span>· {auditElapsed}s</span>
                    </span>
                  </div>
                )}
              </div>
            )}

            <ReactFlow
              nodes={nodes}
              edges={[]}
              nodeTypes={NODE_TYPES}
              onNodesChange={onNodesChange}
              snapToGrid={false}
              panOnDrag
              panOnScroll
              zoomOnScroll
              zoomOnPinch
              minZoom={0.25}
              maxZoom={2}
              fitView
              fitViewOptions={{ padding: 0.24, maxZoom: 0.92 }}
              proOptions={{ hideAttribution: false }}
            >
              <DotGridLayer litRef={glowRef} gap={22} dotSize={2.4} />
              {showMinimap && (
                <MiniMap
                  nodeColor={minimapColor}
                  maskColor="rgba(16, 16, 16, 0.72)"
                  position="bottom-right"
                  pannable
                  zoomable
                />
              )}
              <CanvasControls
                showMinimap={showMinimap}
                onToggleMinimap={() => setShowMinimap((v) => !v)}
                onTidy={handleTidy}
                onFit={() => fitSafeView({ duration: 220 })}
              />
            </ReactFlow>
          </div>

          {/* MOBILE CARD LIST (replaces canvas <= 768px) */}
          <div className={wStyles.mobileScroll}>
            {screen === "new" ? (
              <div className={wStyles.mobileSetupGrid}>
                <div className={wStyles.miniSetupCard}>
                  <div className={wStyles.miniCardHead}>
                    <span className={wStyles.miniCardNum}>01</span>
                    <span className={wStyles.miniCardTitle}>TARGET & SCOPE</span>
                  </div>
                  <div className={wStyles.miniCardBody}>
                    <label className={wStyles.miniField}>
                      <span>App URL</span>
                      <input type="url" className={wStyles.miniInput} value={url} onChange={(e) => { setUrl(e.target.value); setBatchOffset(0); }} placeholder="https://your-app.vercel.app" />
                    </label>
                    <div className={wStyles.miniRow2}>
                      <label className={wStyles.miniField}>
                        <span>Page section</span>
                        <select className={wStyles.miniSelect} value={pageSection} onChange={(e) => { setPageSection(e.target.value as PageSection); setBatchOffset(0); }}>
                          <option value="full">Full page</option>
                          <option value="top">Top (0–33%)</option>
                          <option value="middle">Middle (33–67%)</option>
                          <option value="bottom">Bottom (67–100%)</option>
                        </select>
                      </label>
                      <label className={wStyles.miniField}>
                        <span>Control batch</span>
                        <select className={wStyles.miniSelect} value={batchOffset} onChange={(e) => setBatchOffset(Number(e.target.value))}>
                          <option value={0}>1–30</option>
                          <option value={30}>31–60</option>
                          <option value={60}>61–90</option>
                          <option value={90}>91–120</option>
                        </select>
                      </label>
                    </div>
                    <label className={wStyles.miniField}>
                      <span>Requirements ({requirements.length}/2000)</span>
                      <textarea className={wStyles.miniTextarea} maxLength={2000} value={requirements} onChange={(e) => setRequirements(e.target.value)} placeholder="Optional notes" />
                    </label>
                  </div>
                </div>

                <div className={wStyles.miniSetupCard}>
                  <div className={wStyles.miniCardHead}>
                    <span className={`${wStyles.miniCardNum} ${wStyles.miniCardNumCyan}`}>02</span>
                    <span className={wStyles.miniCardTitle}>DESIGN SCREENS ({designFiles.length}/5)</span>
                  </div>
                  <div className={wStyles.miniCardBody}>
                    <input
                      ref={mobileFileRef}
                      type="file"
                      multiple
                      accept="image/png,image/jpeg"
                      style={{ display: "none" }}
                      onChange={(e) => {
                        handleAddDesignFiles(e.target.files);
                        e.target.value = "";
                      }}
                    />
                    {designFiles.length > 0 && (
                      <div className={wStyles.thumbStrip}>
                        {designFiles.map((f, idx) => (
                          <div key={`${f.name}-${idx}`} className={wStyles.thumbChip}>
                            <img src={designPreviews[idx]} alt={`Section ${idx + 1}: ${f.name}`} className={wStyles.thumbChipImg} />
                            <span className={wStyles.thumbChipLabel}>S{idx + 1}</span>
                            <button type="button" className={wStyles.thumbChipDel} aria-label={`Remove ${f.name}`} onClick={() => handleRemoveDesignFile(idx)}>
                              <IconClose size={10} />
                            </button>
                          </div>
                        ))}
                      </div>
                    )}
                    <button type="button" className={wStyles.miniGhostBtn} disabled={designFiles.length >= 5} onClick={() => mobileFileRef.current?.click()}>
                      <IconUpload size={13} />
                      {designFiles.length === 0 ? "Choose 1–5 PNG / JPEG" : designFiles.length >= 5 ? "Max 5 images loaded" : `Add section (${designFiles.length}/5)`}
                    </button>
                  </div>
                </div>

                <div className={wStyles.miniSetupCard}>
                  <div className={wStyles.miniCardHead}>
                    <span className={`${wStyles.miniCardNum} ${wStyles.miniCardNumViolet}`}>03</span>
                    <span className={wStyles.miniCardTitle}>PERMISSION & SCAN</span>
                  </div>
                  <div className={wStyles.miniCardBody}>
                    <label className={wStyles.miniPerm}>
                      <input type="checkbox" className={wStyles.cardCheckbox} checked={permissionChecked} onChange={(e) => setPermissionChecked(e.target.checked)} />
                      <span>I own this app or have permission to test it.</span>
                    </label>
                    {errorMsg && (
                      <div className={wStyles.miniError} role="alert" style={{ display: "flex", flexDirection: "column", gap: 6 }}>
                        <span>{errorMsg}</span>
                        {errorShowSample && (
                          <Link href="/sample" className={wStyles.sampleInlineLink}>
                            View sample report →
                          </Link>
                        )}
                      </div>
                    )}
                    <button type="button" className={wStyles.scanPrimaryBtn} disabled={loading} onClick={handleScan}>
                      <IconRadar size={15} />
                      {loading ? (
                        <>
                          Scanning
                          <LoadingDots />
                        </>
                      ) : (
                        "Scan page"
                      )}
                    </button>
                    <Link href="/sample" className={wStyles.sampleCardLink}>
                      View sample report (no key needed) →
                    </Link>
                  </div>
                </div>
              </div>
            ) : (
              <>
                <div className={wStyles.topOverlayGroup} style={{ position: "static" }}>
                  <input
                    type="search"
                    className={wStyles.searchInput}
                    style={{ width: "100%" }}
                    value={searchQuery}
                    onChange={(e) => setSearchQuery(e.target.value)}
                    placeholder="Search controls..."
                  />
                  {screen === "review" && (
                    <>
                      <div className={wStyles.bulkBtns} role="group" aria-label="Bulk selection" style={{ width: "100%" }}>
                        <button type="button" className={wStyles.bulkBtn} onClick={handleSelectAll}>All</button>
                        <button type="button" className={wStyles.bulkBtn} onClick={handleSelectSafe}>Safe only</button>
                        <button type="button" className={wStyles.bulkBtn} onClick={handleClearAll}>Deselect all</button>
                      </div>
                      <button type="button" className={`${wStyles.navBtn} ${wStyles.navBtnAmber}`} style={{ width: "100%" }} disabled={loading || selectedIds.size === 0} onClick={handleStartAudit}>
                        <IconPlay size={13} />
                        Start audit ({selectedIds.size}/{controlsList.length})
                      </button>
                    </>
                  )}
                  {screen === "progress" && audit && (
                    <div className={wStyles.progressMiniWrap} style={{ width: "100%", flexWrap: "wrap", justifyContent: "space-between" }}>
                      <div style={{ display: "inline-flex", alignItems: "center", gap: 6 }}>
                        <IconHourglass size={13} />
                        <span>
                          {cancelling ? (
                            <>
                              Cancelling
                              <LoadingDots />
                            </>
                          ) : audit.waiting_for_gemma ? (
                            <>
                              Waiting for Gemma 4
                              <LoadingDots />
                            </>
                          ) : (
                            <>
                              {pct}% · {audit.message.replace(/\.{3}$/, "")}
                              <LoadingDots />
                            </>
                          )}
                        </span>
                      </div>
                      <button
                        type="button"
                        className={wStyles.cancelAuditBtn}
                        disabled={cancelling}
                        onClick={handleCancelAudit}
                      >
                        <IconClose size={11} />
                        {cancelling ? "Cancelling..." : "Cancel audit"}
                      </button>
                      <div className={wStyles.progressMiniTrack} style={{ width: "100%" }}>
                        <div className={wStyles.progressMiniFill} style={{ width: `${pct}%` }} />
                      </div>
                    </div>
                  )}
                  {screen === "report" && audit && (
                    <>
                      <span className={wStyles.passSummary}>
                        {audit.totals.works} of {audit.totals.tested} tested controls passed
                      </span>
                      {scan && (
                        <>
                          <div className={wStyles.bulkBtns} role="group" aria-label="Bulk selection" style={{ width: "100%" }}>
                            <button type="button" className={wStyles.bulkBtn} onClick={handleSelectAll}>All</button>
                            <button type="button" className={wStyles.bulkBtn} onClick={handleSelectSafe}>Safe only</button>
                            <button type="button" className={wStyles.bulkBtn} onClick={handleClearAll}>Deselect all</button>
                          </div>
                          {scan.has_more_controls && (scan.batch_offset || 0) + 30 < (scan.total_available_controls || Infinity) && (
                            <button
                              type="button"
                              className={wStyles.navBtn}
                              style={{ width: "100%" }}
                              disabled={loading || retestingControlId !== null}
                              onClick={handleScanNextBatch}
                            >
                              <IconRadar size={12} />
                              Next 30 ({(scan.batch_offset || 0) + 31}–{Math.min((scan.batch_offset || 0) + 60, scan.total_available_controls || (scan.batch_offset || 0) + 60)})
                            </button>
                          )}
                          <button
                            type="button"
                            className={`${wStyles.navBtn} ${wStyles.navBtnAmber}`}
                            style={{ width: "100%" }}
                            disabled={loading || retestingControlId !== null || selectedIds.size === 0}
                            onClick={handleStartAudit}
                          >
                            <IconPlay size={13} />
                            Start audit ({selectedIds.size}/{controlsList.length})
                          </button>
                        </>
                      )}
                    </>
                  )}
                </div>

                <div className={wStyles.mobileCardsGrid}>
                  {controlsList
                    .filter((c) => doesControlMatch(c.id, c.name))
                    .map((ctrl) => {
                      const st = getStatus(ctrl.id);
                      const res = resultsById.get(ctrl.id);
                      const hasPair = Boolean(res?.before_image && res?.after_image && audit?.id);
                      const previewName = res?.after_image || res?.before_image || null;
                      return (
                        <div
                          key={ctrl.id}
                          role="button"
                          tabIndex={0}
                          className={`${wStyles.ctrlCard} ${st === "broken" ? wStyles.ctrlCardBroken : st === "testing" ? wStyles.ctrlCardTesting : ""}`}
                          onClick={() => handleSelectCard(ctrl.id)}
                          onKeyDown={(e) => { if (e.key === "Enter") handleSelectCard(ctrl.id); }}
                        >
                          {st === "testing" && (
                            <div className={wStyles.testingOrbit} aria-hidden="true" />
                          )}
                          <div className={wStyles.ctrlCardTop}>
                            <label
                              className={`${wStyles.cardCheckToggle} ${selectedIds.has(ctrl.id) ? wStyles.cardCheckToggleOn : ""}`}
                              onClick={(e) => e.stopPropagation()}
                              title={selectedIds.has(ctrl.id) ? "Selected — tap to skip" : "Skipped — tap to include"}
                            >
                              {(screen === "review" || (screen === "report" && Boolean(scan))) && (
                                <input
                                  type="checkbox"
                                  className={wStyles.cardCheckboxBig}
                                  checked={selectedIds.has(ctrl.id)}
                                  onChange={() => toggleControl(ctrl.id)}
                                  aria-label={`Include ${ctrl.name} in audit`}
                                />
                              )}
                              <span className={wStyles.cardIdTag}>#{String(ctrl.id).padStart(2, "0")}</span>
                            </label>
                            <span className={wStyles.cardRolePill}>{ctrl.role}</span>
                          </div>
                          <div className={wStyles.ctrlCardName}>{ctrl.name}</div>
                          {hasPair && audit?.id && res?.before_image && res?.after_image ? (
                            <div className={wStyles.ctrlCardThumb}>
                              <div className={wStyles.splitThumb}>
                                <div className={wStyles.splitPane}>
                                  <AuthImage auth={auth} runId={audit.id} imageName={res.before_image} alt={`Before ${ctrl.name}`} className={wStyles.ctrlCardThumbImg} />
                                  <span className={wStyles.splitTag}>BEFORE</span>
                                </div>
                                <div className={wStyles.splitPane}>
                                  <AuthImage auth={auth} runId={audit.id} imageName={res.after_image} alt={`After ${ctrl.name}`} className={wStyles.ctrlCardThumbImg} />
                                  <span className={wStyles.splitTag}>AFTER</span>
                                </div>
                              </div>
                            </div>
                          ) : previewName && audit?.id ? (
                            <div className={wStyles.ctrlCardThumb}>
                              <AuthImage auth={auth} runId={audit.id} imageName={previewName} alt={ctrl.name} className={wStyles.ctrlCardThumbImg} />
                            </div>
                          ) : null}
                          <div className={wStyles.ctrlCardFoot}>
                            <StatusPill status={st} />
                            {(expectedOverrides[ctrl.id] || purposeOverrides[ctrl.id]) && <span className={wStyles.microTagAmber}>Custom</span>}
                          </div>
                        </div>
                      );
                    })}
                </div>
              </>
            )}
          </div>

          {/* REAL SCAN PROGRESS LOADER */}
          {scanJob && (scanJob.state === "running" || scanJob.state === "queued") && (
            <div className={wStyles.scanLoaderOverlay} role="dialog" aria-label="Scanning page progress">
              <div className={wStyles.scanLoaderCard}>
                <div className={wStyles.scanLoaderTop}>
                  <span className={wStyles.scanLoaderTitle}>
                    {scanJob.waiting_for_gemma ? "Waiting for Gemma 4" : "Scanning Page"}
                    <LoadingDots />
                  </span>
                  <span className={wStyles.scanLoaderPct}>{scanJob.progress}%</span>
                </div>
                <div
                  className={wStyles.scanLoaderTrack}
                  role="progressbar"
                  aria-valuenow={scanJob.progress}
                  aria-valuemin={0}
                  aria-valuemax={100}
                >
                  <div className={wStyles.scanLoaderFill} style={{ width: `${scanJob.progress}%` }} />
                </div>
                <p className={wStyles.scanLoaderStage}>
                  {scanJob.stage.replace(/\.{3}$/, "")}
                  <LoadingDots />
                </p>
                <div className={wStyles.scanLoaderMeta}>
                  <span>{url}</span>
                  <span>Elapsed: {scanElapsed}s</span>
                </div>
              </div>
            </div>
          )}

          {/* BOTTOM-CENTRE GEMMA 4 CHAT & FIX BAR */}
          <BottomInputBar
            note={promptNote}
            onNoteChange={setPromptNote}
            selectedLabel={selectedLabel}
            onClearSelected={() => {
              setPanelMode(null);
              setActiveControlId(null);
              setActiveMissingLabel(null);
            }}
            attachedImages={attachedImages}
            attachedCode={attachedCode}
            onAddFiles={handleAddAttachments}
            onRemoveImage={(idx) => setAttachedImages((prev) => prev.filter((_, i) => i !== idx))}
            onRemoveCode={(idx) => setAttachedCode((prev) => prev.filter((_, i) => i !== idx))}
            selectedCount={fixSelectedCount}
            brokenCount={brokenControlIds.length}
            busy={activeFixLoading}
            panelOpen={Boolean(panelMode)}
            chatMessages={chatMessages}
            chatOpen={chatOpen}
            chatBusy={chatBusy}
            onToggleChat={() => setChatOpen((v) => !v)}
            onRetryChat={handleRetryChat}
            onCopyText={handleCopyText}
            copiedKey={copiedKey}
            onFixSelected={() => {
              const ids = activeControlId !== null ? [activeControlId] : Array.from(selectedIds).slice(0, 4);
              if (ids.length === 0) {
                showToast("Select a control card first.");
                return;
              }
              if (ids.length === 1 && fixCache[`c-${ids[0]}`]) {
                setActiveControlId(ids[0]);
                setPanelMode("control");
                setDetailTab("fix");
                return;
              }
              runGemmaFix("single", ids);
            }}
            onFixAllBroken={() => {
              if (brokenControlIds.length === 0) return;
              if (fixCache["all_broken"]) {
                setPanelMode("all_fix");
                return;
              }
              runGemmaFix("all_broken", brokenControlIds);
            }}
            hasSavedFixPlan={Boolean(fixCache["all_broken"]) && panelMode !== "all_fix"}
            onViewFixPlan={() => {
              setPanelMode("all_fix");
            }}
            onStartAudit={screen === "review" || (screen === "report" && Boolean(scan)) ? handleStartAudit : undefined}
            startAuditCount={selectedIds.size}
            startAuditBusy={loading || retestingControlId !== null}
            onSubmitChat={handleChatSubmit}
          />

          {/* RIGHT-SIDE DETAIL PANEL (BOTTOM SHEET ON MOBILE) */}
          {panelMode && (
            <DetailPanel
              mode={panelMode}
              control={activeControl}
              allControls={controlsList}
              missingLabel={activeMissingLabel}
              plan={activeControlId !== null ? plansById.get(activeControlId) || null : null}
              result={activeControlId !== null ? resultsById.get(activeControlId) || null : null}
              status={activeControlId !== null ? getStatus(activeControlId) : "missing"}
              activeTab={detailTab}
              onTabChange={setDetailTab}
              expectedOverride={activeControlId !== null ? expectedOverrides[activeControlId] || "" : ""}
              purposeOverride={activeControlId !== null ? purposeOverrides[activeControlId] || "" : ""}
              setupStepsOverride={activeControlId !== null ? setupStepsOverrides[activeControlId] : undefined}
              canEditExpected={screen === "review" || screen === "report"}
              canRetest={screen === "report" && Boolean(audit?.id)}
              retesting={activeControlId !== null && retestingControlId === activeControlId}
              onSaveControlInfo={handleSaveControlInfo}
              onRetestControl={handleRetestControl}
              auth={auth}
              auditId={audit?.id || null}
              audit={audit}
              fixData={activeFixData}
              fixLoading={activeFixLoading}
              fixError={activeFixError}
              fixShowSampleLink={activeFixErrorShowSample}
              onAskFix={() => {
                if (panelMode === "all_fix") runGemmaFix("all_broken", brokenControlIds);
                else if (activeControlId !== null) runGemmaFix("single", [activeControlId]);
              }}
              onCopyText={handleCopyText}
              copiedKey={copiedKey}
              onEnlarge={setLightboxSrc}
              onClose={() => {
                setPanelMode(null);
              }}
            />
          )}

          {/* SESSION HISTORY DRAWER */}
          {drawer === "history" && (
            <aside className={wStyles.drawer} role="dialog" aria-label="Session history">
              <div className={wStyles.drawerHead}>
                <span className={wStyles.drawerTitle}>SESSION HISTORY</span>
                <button
                  type="button"
                  className={wStyles.drawerClose}
                  aria-label="Close history"
                  onClick={() => {
                    setDrawer(null);
                    setSidebarTab("canvas");
                  }}
                >
                  <IconClose size={16} />
                </button>
              </div>
              <div className={wStyles.drawerBody}>
                {history.length === 0 ? (
                  <p style={{ color: "var(--on-surface-variant)" }}>
                    No recent audits yet. Completed runs stay saved locally in this browser for 1 hour (even if you visit Home or refresh).
                  </p>
                ) : (
                  <>
                    <div className={wStyles.miniNotice}>
                      <IconInfo size={13} />
                      <span>
                        Saved locally for 1 hour (access codes and API keys are never saved). Use Settings to enter your code or key if screenshots show &quot;Enter access code or key&quot;.
                      </span>
                    </div>
                    {history.map((entry) => (
                      <button
                        key={entry.id}
                        type="button"
                        className={wStyles.historyItem}
                        onClick={() => {
                          setAudit(entry.audit);
                          setAuditId(entry.id);
                          setScan(null);
                          setUrl(entry.url);
                          setFixCache(entry.fixCache || {});
                          setFixLoadingMap({});
                          setFixErrorMap({});
                          setSelectedIds(new Set(entry.audit.results.map((r) => r.control_id)));
                          setPanelMode(null);
                          setFilter("all");
                          setScreen("report");
                          setDrawer(null);
                          setSidebarTab("canvas");
                        }}
                      >
                        <strong style={{ wordBreak: "break-all" }}>{entry.url}</strong>
                        <span style={{ color: "var(--on-surface-variant)" }}>
                          {entry.timestamp} · {entry.audit.totals.works} works · {entry.audit.totals.broken} broken
                          {entry.fixCache?.["all_broken"] ? " · Fix plan saved" : ""}
                        </span>
                      </button>
                    ))}
                    <button
                      type="button"
                      className={wStyles.miniGhostBtn}
                      onClick={() => {
                        setHistory([]);
                        try {
                          window.localStorage.removeItem(HISTORY_STORAGE_KEY);
                        } catch {}
                      }}
                    >
                      Clear history
                    </button>
                  </>
                )}
              </div>
            </aside>
          )}

          {/* SETTINGS DRAWER */}
          {drawer === "settings" && (
            <aside className={wStyles.drawer} role="dialog" aria-label="Workspace settings">
              <div className={wStyles.drawerHead}>
                <span className={wStyles.drawerTitle}>SETTINGS</span>
                <button
                  type="button"
                  className={wStyles.drawerClose}
                  aria-label="Close settings"
                  onClick={() => {
                    setDrawer(null);
                    setSidebarTab("canvas");
                  }}
                >
                  <IconClose size={16} />
                </button>
              </div>
              <div className={wStyles.drawerBody}>
                <div className={wStyles.settingRow}>
                  <span>Theme</span>
                  <ThemeToggle className={wStyles.navBtn} />
                </div>
                <div className={wStyles.settingRow}>
                  <span>Access mode</span>
                  <span className={wStyles.settingVal}>
                    {!auth
                      ? "Not chosen yet"
                      : auth.mode === "code"
                      ? "Access code (in memory)"
                      : "Own Gemma key (in memory)"}
                  </span>
                </div>
                <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                  <button
                    type="button"
                    className={`${wStyles.navBtn} ${wStyles.navBtnAmber}`}
                    onClick={() => {
                      pendingActionRef.current = { kind: "none" };
                      setAccessModalMode(auth?.mode || "code");
                      setAccessModalError(null);
                      setAccessModalNotice(
                        scan || audit
                          ? "Switching your access code or API key starts a fresh New Audit page. Your previous finished audit stays saved in History."
                          : null
                      );
                      setShowAccessModal(true);
                    }}
                  >
                    {auth ? "Switch code / API key" : "Enter code / API key"}
                  </button>
                  {auth && (
                    <button
                      type="button"
                      className={wStyles.navBtn}
                      onClick={() => {
                        setAuth(null);
                        showToast("Cleared access code / API key from memory.");
                      }}
                    >
                      Clear from memory
                    </button>
                  )}
                </div>
                <div className={wStyles.settingRow}>
                  <span>Playwright Chromium</span>
                  <span className={wStyles.settingVal}>{health?.browser_ready ? "Ready" : "Checking"}</span>
                </div>
                <div className={wStyles.settingRow}>
                  <span>Gemma 4 model</span>
                  <span className={wStyles.settingVal}>{health?.gemma_model || "unknown"}</span>
                </div>
                <div className={wStyles.settingRow}>
                  <span>Allow localhost</span>
                  <span className={wStyles.settingVal}>{health?.allow_local ? "true (local dev)" : "false"}</span>
                </div>
                <Link href="/sample" className={wStyles.sampleInlineLink}>
                  <IconInfo size={13} />
                  View sample report
                </Link>
                <div className={wStyles.miniNotice}>
                  <IconInfo size={13} />
                  <span>No database or accounts. Visitor keys stay in RAM for this run only and never fall back to the host key. Runs expire after 1 hour.</span>
                </div>
              </div>
            </aside>
          )}
        </div>
      </div>

      {showAccessModal && (
        <AccessModal
          initialMode={accessModalMode}
          errorMsg={accessModalError}
          noticeMsg={accessModalNotice}
          confirmLabel={
            pendingActionRef.current.kind === "scan"
              ? "Continue & Scan"
              : pendingActionRef.current.kind === "none" && (scan || audit)
              ? "Switch & start new audit"
              : "Continue"
          }
          onConfirm={handleAuthConfirm}
          onClose={() => {
            pendingActionRef.current = { kind: "none" };
            setAccessModalError(null);
            setAccessModalNotice(null);
            setShowAccessModal(false);
          }}
        />
      )}

      {lightboxSrc && (
        <div className={wStyles.lightbox} onClick={() => setLightboxSrc(null)}>
          <div className={wStyles.lightboxInner} onClick={(e) => e.stopPropagation()}>
            <img src={lightboxSrc} alt="Enlarged screenshot" className={wStyles.lightboxImg} />
            <div style={{ display: "flex", justifyContent: "flex-end" }}>
              <button type="button" className={wStyles.navBtn} onClick={() => setLightboxSrc(null)}>
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default function AuditToolPage() {
  return (
    <ReactFlowProvider>
      <AuditWorkspaceInner />
    </ReactFlowProvider>
  );
}
