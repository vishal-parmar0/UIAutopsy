"use client";

import "@xyflow/react/dist/style.css";

import {
  MiniMap,
  ReactFlow,
  ReactFlowProvider,
  useNodesState,
  useReactFlow,
  type Edge,
  type Node,
} from "@xyflow/react";
import Link from "next/link";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  AccessModal,
} from "../../components/workspace/AccessModal";
import {
  DesignNode,
  DesignSetupCard,
  ScanNode,
  ScanSetupCard,
  TargetNode,
  TargetSetupCard,
} from "../../components/workspace/AuditSetupNodes";
import { BottomInputBar } from "../../components/workspace/BottomInputBar";
import { CanvasControls } from "../../components/workspace/CanvasControls";
import { ControlCardNode, ControlCardView } from "../../components/workspace/ControlCardNode";
import {
  DetailPanel,
  type DetailMode,
  type DetailTab,
} from "../../components/workspace/DetailPanel";
import { DotGridLayer } from "../../components/workspace/DotGridLayer";
import { HistoryDrawer } from "../../components/workspace/HistoryDrawer";
import { Lightbox } from "../../components/workspace/Lightbox";
import { MissingCardView, MissingNode } from "../../components/workspace/MissingNode";
import { SettingsDrawer } from "../../components/workspace/SettingsDrawer";
import { SnapshotCardNode, SnapshotCardView } from "../../components/workspace/SnapshotCardNode";
import { WorkspaceSidebar, type SidebarTab } from "../../components/workspace/WorkspaceSidebar";
import { WorkspaceTopNav } from "../../components/workspace/WorkspaceTopNav";
import styles from "../../components/workspace/workspace.module.css";
import {
  ApiError,
  cancelAudit,
  clearProtectedImageCache,
  createAudit,
  fetchHealth,
  getAudit,
  getScanJob,
  retestControl,
  shouldShowSampleLink,
  startScanJob,
} from "../../lib/api";
import {
  clearHistory,
  deleteHistoryEntry,
  loadHistory,
  saveHistoryEntry,
} from "../../lib/history";
import type {
  Audit,
  AuditResult,
  AuthCredentials,
  AuthMode,
  GemmaModelId,
  HealthResponse,
  HistoryEntry,
  MissingItem,
  ScanJobStatus,
  ScanResponse,
  SectionType,
  SetupStep,
  VerdictStatus,
} from "../../lib/types";

const MAX_BATCH = 30;
const SCAN_POLL_MS = 600;
const AUDIT_POLL_MS = 1500;
const WAKE_NOTICE_MS = 2500;

const NODE_TYPES = {
  target: TargetNode,
  design: DesignNode,
  scan: ScanNode,
  snapshot: SnapshotCardNode,
  control: ControlCardNode,
  missing: MissingNode,
};

function validateClientUrl(raw: string): string | null {
  const trimmed = raw.trim();
  if (!trimmed) return "Enter a target URL (http:// or https://).";
  try {
    const parsed = new URL(trimmed);
    if (parsed.protocol !== "http:" && parsed.protocol !== "https:") {
      return "Only http:// and https:// URLs are supported.";
    }
    if (!parsed.hostname) return "URL must contain a valid hostname.";
    return null;
  } catch {
    return "Enter a valid URL starting with http:// or https://.";
  }
}

function AuditWorkspaceInner() {
  const { fitView } = useReactFlow();
  const dotLitRef = useRef<HTMLDivElement | null>(null);
  const scanTimerRef = useRef<number | null>(null);
  const auditTimerRef = useRef<number | null>(null);
  const wakeTimerRef = useRef<number | null>(null);
  const [nodes, setNodes, onNodesChange] = useNodesState<Node>([]);
  const customPositionsRef = useRef<Map<string, { x: number; y: number }>>(new Map());

  // RAM-only credentials (never written to localStorage/sessionStorage/cookies).
  const [authMode, setAuthMode] = useState<AuthMode>("code");
  const [authValue, setAuthValue] = useState("");
  const [selectedModel, setSelectedModel] = useState<GemmaModelId>("gemma-4-26b-a4b-it");
  const [showAccessModal, setShowAccessModal] = useState(false);
  const [accessError, setAccessError] = useState<string | null>(null);
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [wakingServer, setWakingServer] = useState(false);

  // Setup state
  const [targetUrl, setTargetUrl] = useState("");
  const [urlError, setUrlError] = useState<string | null>(null);
  const [permissionConfirmed, setPermissionConfirmed] = useState(false);
  const [designFiles, setDesignFiles] = useState<File[]>([]);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [requirements, setRequirements] = useState("");
  const [section, setSection] = useState<SectionType>("full");
  const [batchOffset, setBatchOffset] = useState(0);
  const [analyzeWithAi, setAnalyzeWithAi] = useState(true);

  // Workflow state
  const [scanJob, setScanJob] = useState<ScanJobStatus | null>(null);
  const [scanResult, setScanResult] = useState<ScanResponse | null>(null);
  const [audit, setAudit] = useState<Audit | null>(null);
  const [checkedIds, setCheckedIds] = useState<number[]>([]);
  const [isScanning, setIsScanning] = useState(false);
  const [isAuditing, setIsAuditing] = useState(false);
  const [retestingId, setRetestingId] = useState<number | null>(null);
  const [globalError, setGlobalError] = useState<ApiError | Error | null>(null);

  // Overrides per control
  const [purposeOverrides, setPurposeOverrides] = useState<Record<string, string>>({});
  const [expectedOverrides, setExpectedOverrides] = useState<Record<string, string>>({});
  const [setupOverrides, setSetupOverrides] = useState<Record<string, SetupStep[]>>({});

  // UI chrome state
  const [sidebarTab, setSidebarTab] = useState<SidebarTab>("canvas");
  const [showMinimap, setShowMinimap] = useState(true);
  const [searchQuery, setSearchQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState<"all" | VerdictStatus>("all");
  const [roleFilter, setRoleFilter] = useState<string>("all");
  const [selectedControlId, setSelectedControlId] = useState<number | null>(null);
  const [selectedMissing, setSelectedMissing] = useState<MissingItem | null>(null);
  const [detailMode, setDetailMode] = useState<DetailMode | null>(null);
  const [detailTab, setDetailTab] = useState<DetailTab>("overview");
  const [lightbox, setLightbox] = useState<{ src: string; alt: string } | null>(null);
  const [history, setHistory] = useState<HistoryEntry[]>([]);

  const auth: AuthCredentials = useMemo(
    () => ({ mode: authMode, value: authValue, model: selectedModel }),
    [authMode, authValue, selectedModel]
  );

  // Initial health check & history load
  useEffect(() => {
    setHistory(loadHistory());
    const timer = window.setTimeout(() => setWakingServer(true), WAKE_NOTICE_MS);
    fetchHealth()
      .then((h) => {
        setHealth(h);
        if (h.gemma_model === "gemma-4-26b-a4b-it" || h.gemma_model === "gemma-4-31b-it") {
          setSelectedModel(h.gemma_model);
        }
      })
      .catch(() => {
        // Backend may be offline initially; handle honestly on user actions.
      })
      .finally(() => {
        window.clearTimeout(timer);
        setWakingServer(false);
      });

    return () => {
      window.clearTimeout(timer);
      if (scanTimerRef.current !== null) window.clearTimeout(scanTimerRef.current);
      if (auditTimerRef.current !== null) window.clearTimeout(auditTimerRef.current);
      if (wakeTimerRef.current !== null) window.clearTimeout(wakeTimerRef.current);
      clearProtectedImageCache();
    };
  }, []);

  const stopTimers = () => {
    if (scanTimerRef.current !== null) {
      window.clearTimeout(scanTimerRef.current);
      scanTimerRef.current = null;
    }
    if (auditTimerRef.current !== null) {
      window.clearTimeout(auditTimerRef.current);
      auditTimerRef.current = null;
    }
  };

  const handleAddFiles = useCallback((files: FileList | null) => {
    if (!files) return;
    setUploadError(null);
    setDesignFiles((prev) => {
      const next = [...prev];
      for (const file of Array.from(files)) {
        if (next.length >= 5) {
          setUploadError("Maximum 5 design screenshots allowed.");
          break;
        }
        const okType =
          file.type === "image/png" ||
          file.type === "image/jpeg" ||
          /\.(png|jpe?g)$/i.test(file.name);
        if (!okType) {
          setUploadError(`${file.name}: only PNG and JPEG images are allowed.`);
          continue;
        }
        if (file.size > 5 * 1024 * 1024) {
          setUploadError(`${file.name}: exceeds the 5 MB per-image limit.`);
          continue;
        }
        const combined = next.reduce((s, f) => s + f.size, 0) + file.size;
        if (combined > 15 * 1024 * 1024) {
          setUploadError("Combined design screenshots exceed the 15 MB limit.");
          break;
        }
        next.push(file);
      }
      return next;
    });
  }, []);

  const handleRemoveFile = useCallback((index: number) => {
    setUploadError(null);
    setDesignFiles((prev) => prev.filter((_, i) => i !== index));
  }, []);

  const handleStartScan = useCallback(async () => {
    const errText = validateClientUrl(targetUrl);
    if (errText) {
      setUrlError(errText);
      return;
    }
    setUrlError(null);
    if (!permissionConfirmed) {
      setGlobalError(new Error("Confirm permission to audit this website before scanning."));
      return;
    }
    if (designFiles.length === 0) {
      setUploadError("Upload 1–5 PNG or JPEG design screenshots before scanning.");
      return;
    }
    if (!authValue.trim()) {
      setAccessError(null);
      setShowAccessModal(true);
      return;
    }

    stopTimers();
    setGlobalError(null);
    setAudit(null);
    setScanResult(null);
    setCheckedIds([]);
    setSelectedControlId(null);
    setDetailMode(null);
    setPurposeOverrides({});
    setExpectedOverrides({});
    setSetupOverrides({});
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
            setCheckedIds(status.result.controls.slice(0, MAX_BATCH).map((c) => c.id));
            setIsScanning(false);
            window.setTimeout(() => void fitView({ padding: 0.14, duration: 220 }), 80);
            return;
          }
          if (status.state === "failed") {
            setIsScanning(false);
            setGlobalError(
              new ApiError(
                422,
                status.error_code ?? "scan_failed",
                status.error ?? "Scan failed."
              )
            );
            return;
          }
          scanTimerRef.current = window.setTimeout(() => void poll(scanId), SCAN_POLL_MS);
        } catch (err) {
          setIsScanning(false);
          if (err instanceof ApiError && err.status === 401) {
            setAccessError(err.message);
            setShowAccessModal(true);
          }
          setGlobalError(err instanceof Error ? err : new Error("Failed polling scan."));
        }
      };

      scanTimerRef.current = window.setTimeout(() => void poll(initial.scan_id), SCAN_POLL_MS);
    } catch (err) {
      setIsScanning(false);
      if (err instanceof ApiError && err.status === 401) {
        setAccessError(err.message);
        setShowAccessModal(true);
      }
      setGlobalError(err instanceof Error ? err : new Error("Could not start scan."));
    }
  }, [
    targetUrl,
    permissionConfirmed,
    designFiles,
    authValue,
    requirements,
    section,
    batchOffset,
    auth,
    fitView,
  ]);

  const handleStartAudit = useCallback(async () => {
    if (!scanResult) return;
    if (checkedIds.length === 0) {
      setGlobalError(new Error("Select at least one control to audit."));
      return;
    }
    if (!authValue.trim()) {
      setShowAccessModal(true);
      return;
    }

    stopTimers();
    setGlobalError(null);
    setIsAuditing(true);
    try {
      const { audit_id } = await createAudit(
        {
          scan_id: scanResult.scan_id,
          control_ids: checkedIds,
          purpose_overrides: purposeOverrides,
          expected_overrides: expectedOverrides,
          setup_steps_overrides: setupOverrides,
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
            if (current.state === "done") {
              setHistory(
                saveHistoryEntry({
                  id: current.id,
                  savedAt: Date.now(),
                  url: current.url,
                  pageTitle: scanResult.page_title,
                  summary: current.message,
                  auditId: current.id,
                  scanId: scanResult.scan_id,
                  totals: current.totals,
                  results: current.results,
                  controls: current.controls,
                  missing: current.missing,
                })
              );
            }
            return;
          }
          auditTimerRef.current = window.setTimeout(() => void poll(), AUDIT_POLL_MS);
        } catch (err) {
          setIsAuditing(false);
          setGlobalError(err instanceof Error ? err : new Error("Failed polling audit."));
        }
      };

      auditTimerRef.current = window.setTimeout(() => void poll(), 700);
    } catch (err) {
      setIsAuditing(false);
      if (err instanceof ApiError && err.status === 401) {
        setAccessError(err.message);
        setShowAccessModal(true);
      }
      setGlobalError(err instanceof Error ? err : new Error("Could not start audit."));
    }
  }, [
    scanResult,
    checkedIds,
    authValue,
    purposeOverrides,
    expectedOverrides,
    setupOverrides,
    analyzeWithAi,
    auth,
  ]);

  const handleCancelAudit = async () => {
    if (!audit) return;
    stopTimers();
    try {
      const stopped = await cancelAudit(audit.id, auth);
      setAudit(stopped);
    } catch (err) {
      setGlobalError(err instanceof Error ? err : new Error("Could not cancel audit."));
    } finally {
      setIsAuditing(false);
    }
  };

  const handleRetest = async (
    controlId: number,
    purpose: string,
    expected: string,
    steps: SetupStep[]
  ) => {
    if (!audit) return;
    setGlobalError(null);
    setRetestingId(controlId);
    try {
      const updated = await retestControl(
        audit.id,
        {
          control_id: controlId,
          purpose: purpose || null,
          expected_change: expected || null,
          setup_steps: steps,
          analyze_with_ai: analyzeWithAi,
        },
        auth
      );
      setAudit(updated);
      setPurposeOverrides((p) => ({ ...p, [String(controlId)]: purpose }));
      setExpectedOverrides((p) => ({ ...p, [String(controlId)]: expected }));
      setSetupOverrides((p) => ({ ...p, [String(controlId)]: steps }));
    } catch (err) {
      setGlobalError(err instanceof Error ? err : new Error("Control re-test failed."));
    } finally {
      setRetestingId(null);
    }
  };

  const handleResetNew = () => {
    stopTimers();
    setScanJob(null);
    setScanResult(null);
    setAudit(null);
    setCheckedIds([]);
    setDetailMode(null);
    setSelectedControlId(null);
    setSelectedMissing(null);
    setGlobalError(null);
    setSidebarTab("canvas");
    customPositionsRef.current.clear();
    window.setTimeout(() => void fitView({ padding: 0.16, duration: 180 }), 60);
  };

  const handleOpenHistory = (entry: HistoryEntry) => {
    stopTimers();
    setGlobalError(null);
    setAudit({
      id: entry.auditId ?? entry.id,
      url: entry.url,
      state: "done",
      done: entry.totals.tested,
      total: entry.totals.tested,
      ai_done: 0,
      ai_total: 0,
      ai_stage: "snapshot",
      message: entry.summary,
      results: entry.results,
      totals: entry.totals,
      missing: entry.missing,
      controls: entry.controls,
      plans: [],
      error: null,
      waiting_for_gemma: false,
    });
    setScanResult({
      scan_id: entry.scanId,
      url: entry.url,
      page_title: entry.pageTitle,
      screenshot_image: "",
      slice_images: [],
      viewport_width: 1280,
      viewport_height: 720,
      page_height: 720,
      section: "full",
      batch_offset: 0,
      total_available_controls: entry.controls.length,
      has_more_controls: false,
      controls: entry.controls,
      omitted_controls: 0,
      plans: [],
      missing: entry.missing,
      gemma_available: false,
      warning: "Loaded from local session history (images may expire after 1 hour).",
      controls_note: null,
    });
    setTargetUrl(entry.url);
    setSidebarTab("canvas");
    window.setTimeout(() => void fitView({ padding: 0.16, duration: 180 }), 80);
  };

  const resultsById = useMemo(
    () => new Map<number, AuditResult>((audit?.results ?? []).map((r) => [r.control_id, r])),
    [audit]
  );

  const plansById = useMemo(() => {
    const src = audit?.plans?.length ? audit.plans : scanResult?.plans ?? [];
    return new Map(src.map((p) => [p.control_id, p]));
  }, [audit, scanResult]);

  const allControls = useMemo(
    () => audit?.controls ?? scanResult?.controls ?? [],
    [audit, scanResult]
  );

  const availableRoles = useMemo(
    () => Array.from(new Set(allControls.map((c) => c.role))).sort(),
    [allControls]
  );

  const filteredControls = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return allControls.filter((c) => {
      if (roleFilter !== "all" && c.role !== roleFilter) return false;
      if (statusFilter !== "all") {
        const res = resultsById.get(c.id);
        if (!res || res.deterministic_verdict.status !== statusFilter) return false;
      }
      if (q && !c.name.toLowerCase().includes(q) && !c.role.toLowerCase().includes(q)) {
        return false;
      }
      return true;
    });
  }, [allControls, roleFilter, statusFilter, searchQuery, resultsById]);

  const missingItems = useMemo(
    () => audit?.missing ?? scanResult?.missing ?? [],
    [audit, scanResult]
  );

  const toggleCheck = useCallback((id: number) => {
    setCheckedIds((prev) =>
      prev.includes(id)
        ? prev.filter((x) => x !== id)
        : prev.length < MAX_BATCH
          ? [...prev, id]
          : prev
    );
  }, []);

  const selectControl = useCallback((id: number) => {
    setSelectedControlId(id);
    setSelectedMissing(null);
    setDetailMode("control");
    setDetailTab("overview");
  }, []);

  const selectMissing = useCallback((item: MissingItem) => {
    setSelectedMissing(item);
    setSelectedControlId(null);
    setDetailMode("missing");
  }, []);

  const openLightbox = useCallback((src: string, alt: string) => {
    setLightbox({ src, alt });
  }, []);

  const handleTidy = useCallback(() => {
    customPositionsRef.current.clear();
    window.setTimeout(() => void fitView({ padding: 0.14, duration: 200 }), 40);
  }, [fitView]);

  const buildNodes = useCallback((): Node[] => {
    const pos = (id: string, defX: number, defY: number) =>
      customPositionsRef.current.get(id) ?? { x: defX, y: defY };

    const canScan = Boolean(targetUrl.trim() && designFiles.length > 0 && permissionConfirmed);
    const list: Node[] = [
      {
        id: "setup-target",
        type: "target",
        position: pos("setup-target", 0, 0),
        data: {
          targetUrl,
          urlError,
          permissionConfirmed,
          hasAuth: Boolean(authValue.trim()),
          onUrlChange: (v: string) => {
            setTargetUrl(v);
            if (urlError) setUrlError(null);
          },
          onPermissionChange: setPermissionConfirmed,
          onOpenAccess: () => {
            setAccessError(null);
            setShowAccessModal(true);
          },
        },
      },
      {
        id: "setup-design",
        type: "design",
        position: pos("setup-design", 332, 0),
        data: {
          files: designFiles,
          requirements,
          uploadError,
          onAddFiles: handleAddFiles,
          onRemoveFile: handleRemoveFile,
          onRequirementsChange: setRequirements,
        },
      },
      {
        id: "setup-scan",
        type: "scan",
        position: pos("setup-scan", 664, 0),
        data: {
          section,
          batchOffset,
          isScanning,
          canScan,
          scanJob,
          wakingServer,
          onSectionChange: setSection,
          onOffsetChange: setBatchOffset,
          onStartScan: () => void handleStartScan(),
        },
      },
    ];

    if (scanResult) {
      list.push({
        id: "snapshot",
        type: "snapshot",
        position: pos("snapshot", 0, 390),
        data: {
          scan: scanResult,
          auth,
          onLightbox: openLightbox,
        },
      });

      const cols = 3;
      filteredControls.forEach((ctrl, idx) => {
        const col = idx % cols;
        const row = Math.floor(idx / cols);
        const key = String(ctrl.id);
        const hasCustom = Boolean(
          purposeOverrides[key] || expectedOverrides[key] || setupOverrides[key]?.length
        );
        list.push({
          id: `ctrl-${ctrl.id}`,
          type: "control",
          position: pos(`ctrl-${ctrl.id}`, 460 + col * 292, 390 + row * 218),
          data: {
            control: ctrl,
            plan: plansById.get(ctrl.id),
            result: resultsById.get(ctrl.id),
            auditId: audit?.id ?? null,
            auth,
            checked: checkedIds.includes(ctrl.id),
            selected: selectedControlId === ctrl.id && detailMode === "control",
            custom: hasCustom,
            testing: isAuditing && !resultsById.has(ctrl.id) && checkedIds.includes(ctrl.id),
            onToggleCheck: toggleCheck,
            onSelect: selectControl,
            onLightbox: openLightbox,
          },
        });
      });

      missingItems.forEach((item, idx) => {
        list.push({
          id: `missing-${idx}`,
          type: "missing",
          position: pos(`missing-${idx}`, 0, 740 + idx * 130),
          data: {
            item,
            onSelect: selectMissing,
          },
        });
      });
    }

    return list;
  }, [
    targetUrl,
    urlError,
    permissionConfirmed,
    authValue,
    designFiles,
    requirements,
    uploadError,
    section,
    batchOffset,
    isScanning,
    scanJob,
    wakingServer,
    scanResult,
    filteredControls,
    missingItems,
    auth,
    plansById,
    resultsById,
    audit,
    checkedIds,
    selectedControlId,
    detailMode,
    isAuditing,
    purposeOverrides,
    expectedOverrides,
    setupOverrides,
    handleAddFiles,
    handleRemoveFile,
    handleStartScan,
    toggleCheck,
    selectControl,
    selectMissing,
    openLightbox,
  ]);

  useEffect(() => {
    setNodes(buildNodes());
  }, [buildNodes, setNodes]);

  const edges: Edge[] = useMemo(() => [], []);

  const selectedControl = allControls.find((c) => c.id === selectedControlId);
  const selectedPlan = selectedControl ? plansById.get(selectedControl.id) : undefined;
  const selectedResult = selectedControl ? resultsById.get(selectedControl.id) : undefined;
  const selKey = selectedControl ? String(selectedControl.id) : "";

  const statusLabel = isScanning
    ? "Scanning"
    : isAuditing
      ? `Auditing ${audit?.done ?? 0}/${audit?.total ?? checkedIds.length}`
      : audit?.state === "done"
        ? "DONE · New"
        : globalError
          ? "Error"
          : scanResult
            ? "Ready"
            : "Idle";
  const statusKind = isScanning || isAuditing
    ? "running"
    : audit?.state === "done"
      ? "done"
      : globalError
        ? "error"
        : "idle";

  const handlePointerMove = (e: React.PointerEvent<HTMLDivElement>) => {
    if (!dotLitRef.current) return;
    const rect = e.currentTarget.getBoundingClientRect();
    dotLitRef.current.style.setProperty("--mx", `${e.clientX - rect.left}px`);
    dotLitRef.current.style.setProperty("--my", `${e.clientY - rect.top}px`);
  };

  return (
    <div className={styles.root}>
      <WorkspaceTopNav
        targetUrl={targetUrl}
        onUrlChange={(v) => {
          setTargetUrl(v);
          if (urlError) setUrlError(null);
        }}
        onUrlEnter={() => void handleStartScan()}
        statusLabel={statusLabel}
        statusKind={statusKind}
        audit={audit}
        scan={scanResult}
        onDoneClick={handleResetNew}
      />

      <div className={styles.body}>
        <WorkspaceSidebar
          active={sidebarTab}
          historyCount={history.length}
          onSelect={(tab) => {
            if (tab === "new") {
              handleResetNew();
              return;
            }
            if (tab === "results" && audit) {
              setSelectedControlId(null);
              setDetailMode("all_fix");
              setSidebarTab("canvas");
              return;
            }
            setSidebarTab((prev) => (prev === tab && tab !== "canvas" ? "canvas" : tab));
          }}
        />

        <main className={styles.canvasArea} onPointerMove={handlePointerMove}>
          {/* Desktop / Tablet React Flow Canvas */}
          <div className={styles.desktopCanvasWrap} style={{ width: "100%", height: "100%" }}>
            <ReactFlow
              nodes={nodes}
              edges={edges}
              nodeTypes={NODE_TYPES}
              onNodesChange={(changes) => {
                onNodesChange(changes);
                for (const ch of changes) {
                  if (ch.type === "position" && ch.position) {
                    customPositionsRef.current.set(ch.id, ch.position);
                  }
                }
              }}
              minZoom={0.25}
              maxZoom={2}
              fitView
              fitViewOptions={{ padding: 0.16 }}
              proOptions={{ hideAttribution: true }}
            >
              <DotGridLayer litRef={dotLitRef} />
              {showMinimap && (
                <MiniMap
                  pannable
                  zoomable
                  style={{
                    background: "var(--surface-container-low)",
                    border: "2px solid var(--outline)",
                    right: 12,
                    bottom: 72,
                  }}
                />
              )}
              <CanvasControls
                showMinimap={showMinimap}
                onToggleMinimap={() => setShowMinimap((v) => !v)}
                onTidy={handleTidy}
              />
            </ReactFlow>
          </div>

          {/* Floating Desktop Toolbar (filters, selection, honest totals) */}
          {scanResult && (
            <div className={styles.floatingToolbar}>
              <div className={styles.toolbarGroup}>
                <input
                  className={styles.searchInput}
                  type="search"
                  placeholder="Filter controls..."
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                />
                {(["all", "works", "broken", "unclear", "not_found"] as const).map((st) => (
                  <button
                    key={st}
                    type="button"
                    className={`${styles.pill} ${statusFilter === st ? styles.pillActive : ""}`}
                    onClick={() => setStatusFilter(st)}
                  >
                    {st === "not_found" ? "Not found" : st}
                  </button>
                ))}
                <select
                  className={styles.pill}
                  value={roleFilter}
                  onChange={(e) => setRoleFilter(e.target.value)}
                  aria-label="Filter by element type"
                >
                  <option value="all">All types</option>
                  {availableRoles.map((r) => (
                    <option key={r} value={r}>
                      {r}
                    </option>
                  ))}
                </select>
              </div>

              <div className={styles.toolbarGroup}>
                <button
                  type="button"
                  className={styles.pill}
                  onClick={() =>
                    setCheckedIds(allControls.slice(0, MAX_BATCH).map((c) => c.id))
                  }
                >
                  All
                </button>
                <button
                  type="button"
                  className={styles.pill}
                  onClick={() =>
                    setCheckedIds(
                      allControls
                        .filter((c) => !c.disabled && !plansById.get(c.id)?.risky)
                        .slice(0, MAX_BATCH)
                        .map((c) => c.id)
                    )
                  }
                >
                  Safe only
                </button>
                <button type="button" className={styles.pill} onClick={() => setCheckedIds([])}>
                  None
                </button>
                <label className={styles.row} style={{ fontSize: 10, cursor: "pointer" }}>
                  <input
                    type="checkbox"
                    checked={analyzeWithAi}
                    onChange={(e) => setAnalyzeWithAi(e.target.checked)}
                  />
                  Gemma 4
                </label>
                {!isAuditing ? (
                  <button
                    type="button"
                    className={`${styles.btn} ${styles.btnSmall} ${styles.btnAmber}`}
                    disabled={checkedIds.length === 0}
                    onClick={() => void handleStartAudit()}
                  >
                    Start audit ({checkedIds.length})
                  </button>
                ) : (
                  <button
                    type="button"
                    className={`${styles.btn} ${styles.btnSmall} ${styles.btnCoral}`}
                    onClick={() => void handleCancelAudit()}
                  >
                    Cancel
                  </button>
                )}
              </div>

              {audit && (
                <div className={styles.toolbarGroup}>
                  <div className={styles.totalsStrip}>
                    <span className={styles.totalTag}>
                      {audit.totals.works}/{audit.totals.tested} passed
                    </span>
                    <span className={`${styles.badge} ${styles.badgeWorks}`}>
                      W {audit.totals.works}
                    </span>
                    <span className={`${styles.badge} ${styles.badgeBroken}`}>
                      B {audit.totals.broken}
                    </span>
                    <span className={`${styles.badge} ${styles.badgeUnclear}`}>
                      U {audit.totals.unclear}
                    </span>
                    <span className={`${styles.badge} ${styles.badgeNotFound}`}>
                      NF {audit.totals.not_found}
                    </span>
                  </div>
                </div>
              )}
            </div>
          )}

          {/* Global error banner */}
          {globalError && !showAccessModal && (
            <div className={styles.errorBanner} role="alert">
              <span>
                <strong>{globalError instanceof ApiError ? globalError.code : "error"}:</strong>{" "}
                {globalError.message}
              </span>
              <div className={styles.row}>
                {shouldShowSampleLink(globalError) && (
                  <Link href="/sample" className={`${styles.btn} ${styles.btnSmall}`}>
                    View sample report →
                  </Link>
                )}
                <button
                  type="button"
                  className={`${styles.btn} ${styles.btnSmall}`}
                  onClick={() => setGlobalError(null)}
                >
                  Dismiss
                </button>
              </div>
            </div>
          )}

          {/* Mobile Card-List Layout (<= 768px) */}
          <div className={styles.mobileListView}>
            <TargetSetupCard
              data={{
                targetUrl,
                urlError,
                permissionConfirmed,
                hasAuth: Boolean(authValue.trim()),
                onUrlChange: (v: string) => {
                  setTargetUrl(v);
                  if (urlError) setUrlError(null);
                },
                onPermissionChange: setPermissionConfirmed,
                onOpenAccess: () => setShowAccessModal(true),
              }}
            />
            <DesignSetupCard
              data={{
                files: designFiles,
                requirements,
                uploadError,
                onAddFiles: handleAddFiles,
                onRemoveFile: handleRemoveFile,
                onRequirementsChange: setRequirements,
              }}
            />
            <ScanSetupCard
              data={{
                section,
                batchOffset,
                isScanning,
                canScan: Boolean(targetUrl.trim() && designFiles.length > 0 && permissionConfirmed),
                scanJob,
                wakingServer,
                onSectionChange: setSection,
                onOffsetChange: setBatchOffset,
                onStartScan: () => void handleStartScan(),
              }}
            />
            {scanResult && (
              <>
                <SnapshotCardView
                  data={{ scan: scanResult, auth, onLightbox: openLightbox }}
                />
                <div className={styles.toolbarGroup} style={{ justifyContent: "space-between" }}>
                  <span className={styles.hint}>
                    {checkedIds.length}/{allControls.length} selected
                  </span>
                  {!isAuditing ? (
                    <button
                      type="button"
                      className={`${styles.btn} ${styles.btnSmall} ${styles.btnAmber}`}
                      disabled={checkedIds.length === 0}
                      onClick={() => void handleStartAudit()}
                    >
                      Start audit ({checkedIds.length})
                    </button>
                  ) : (
                    <button
                      type="button"
                      className={`${styles.btn} ${styles.btnSmall} ${styles.btnCoral}`}
                      onClick={() => void handleCancelAudit()}
                    >
                      Cancel
                    </button>
                  )}
                </div>
                {filteredControls.map((ctrl) => (
                  <ControlCardView
                    key={ctrl.id}
                    data={{
                      control: ctrl,
                      plan: plansById.get(ctrl.id),
                      result: resultsById.get(ctrl.id),
                      auditId: audit?.id ?? null,
                      auth,
                      checked: checkedIds.includes(ctrl.id),
                      selected: selectedControlId === ctrl.id && detailMode === "control",
                      custom: Boolean(
                        purposeOverrides[String(ctrl.id)] ||
                          expectedOverrides[String(ctrl.id)] ||
                          setupOverrides[String(ctrl.id)]?.length
                      ),
                      testing: isAuditing && !resultsById.has(ctrl.id) && checkedIds.includes(ctrl.id),
                      onToggleCheck: toggleCheck,
                      onSelect: selectControl,
                      onLightbox: openLightbox,
                    }}
                  />
                ))}
                {missingItems.map((item, idx) => (
                  <MissingCardView key={idx} data={{ item, onSelect: selectMissing }} />
                ))}
              </>
            )}
          </div>

          {/* Expandable Bottom Chat Dock (POST /chat) */}
          <BottomInputBar
            auth={auth}
            auditId={audit?.id ?? null}
            scanId={scanResult?.scan_id ?? null}
            selectedControlId={selectedControlId}
            selectedLabel={selectedControl ? `#${selectedControl.id} ${selectedControl.name}` : null}
            onOpenAllBrokenFix={() => {
              setSelectedControlId(null);
              setDetailMode("all_fix");
            }}
            onAuthError={(msg) => {
              setAccessError(msg);
              setShowAccessModal(true);
            }}
          />

          {/* Drawers & Detail Panel */}
          {sidebarTab === "history" && (
            <HistoryDrawer
              entries={history}
              onOpen={handleOpenHistory}
              onDelete={(id) => setHistory(deleteHistoryEntry(id))}
              onClearAll={() => setHistory(clearHistory())}
              onClose={() => setSidebarTab("canvas")}
            />
          )}

          {sidebarTab === "settings" && (
            <SettingsDrawer
              authMode={authMode}
              hasAuth={Boolean(authValue.trim())}
              selectedModel={selectedModel}
              health={health}
              onModelChange={setSelectedModel}
              onOpenAccess={() => setShowAccessModal(true)}
              onClearSession={() => {
                setAuthValue("");
                clearProtectedImageCache();
              }}
              onClose={() => setSidebarTab("canvas")}
            />
          )}

          {detailMode && (
            <DetailPanel
              mode={detailMode}
              control={selectedControl}
              allControls={allControls}
              plan={selectedPlan}
              result={selectedResult}
              missingItem={selectedMissing ?? undefined}
              audit={audit}
              auth={auth}
              activeTab={detailTab}
              draftPurpose={purposeOverrides[selKey] ?? selectedPlan?.purpose ?? ""}
              draftExpected={expectedOverrides[selKey] ?? selectedPlan?.expected_change ?? ""}
              draftSteps={setupOverrides[selKey] ?? selectedPlan?.setup_steps ?? []}
              canRetest={Boolean(audit && selectedControl && !isAuditing)}
              retesting={Boolean(selectedControl && retestingId === selectedControl.id)}
              onTabChange={setDetailTab}
              onSaveOverrides={(purpose, expected, steps) => {
                if (!selectedControl) return;
                const k = String(selectedControl.id);
                setPurposeOverrides((p) => ({ ...p, [k]: purpose }));
                setExpectedOverrides((p) => ({ ...p, [k]: expected }));
                setSetupOverrides((p) => ({ ...p, [k]: steps }));
              }}
              onResetOverrides={() => {
                if (!selectedControl) return;
                const k = String(selectedControl.id);
                setPurposeOverrides((p) => {
                  const n = { ...p };
                  delete n[k];
                  return n;
                });
                setExpectedOverrides((p) => {
                  const n = { ...p };
                  delete n[k];
                  return n;
                });
                setSetupOverrides((p) => {
                  const n = { ...p };
                  delete n[k];
                  return n;
                });
              }}
              onRetest={(purpose, expected, steps) => {
                if (!selectedControl) return;
                void handleRetest(selectedControl.id, purpose, expected, steps);
              }}
              onLightbox={openLightbox}
              onClose={() => setDetailMode(null)}
              onAuthError={(msg) => {
                setAccessError(msg);
                setShowAccessModal(true);
              }}
            />
          )}
        </main>
      </div>

      {showAccessModal && (
        <AccessModal
          initialMode={authMode}
          errorMsg={accessError}
          onConfirm={(mode, val) => {
            setAuthMode(mode);
            setAuthValue(val);
            setAccessError(null);
            setShowAccessModal(false);
          }}
          onClose={() => setShowAccessModal(false)}
        />
      )}

      {lightbox && (
        <Lightbox src={lightbox.src} alt={lightbox.alt} onClose={() => setLightbox(null)} />
      )}
    </div>
  );
}

export default function AuditPage() {
  return (
    <ReactFlowProvider>
      <AuditWorkspaceInner />
    </ReactFlowProvider>
  );
}
