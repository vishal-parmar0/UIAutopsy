"use client";

import type { NodeProps } from "@xyflow/react";
import { useEffect, useState } from "react";
import type { ScanJobStatus, SectionType } from "../../lib/types";
import { LoadingDots } from "../LoadingDots";
import styles from "./workspace.module.css";

export interface TargetNodeData extends Record<string, unknown> {
  targetUrl: string;
  urlError: string | null;
  permissionConfirmed: boolean;
  onUrlChange: (url: string) => void;
  onPermissionChange: (checked: boolean) => void;
  hasAuth: boolean;
  onOpenAccess: () => void;
}

export interface DesignNodeData extends Record<string, unknown> {
  files: File[];
  requirements: string;
  uploadError: string | null;
  onAddFiles: (files: FileList | null) => void;
  onRemoveFile: (index: number) => void;
  onRequirementsChange: (value: string) => void;
}

export interface ScanNodeData extends Record<string, unknown> {
  section: SectionType;
  batchOffset: number;
  isScanning: boolean;
  canScan: boolean;
  scanJob: ScanJobStatus | null;
  wakingServer: boolean;
  onSectionChange: (s: SectionType) => void;
  onOffsetChange: (n: number) => void;
  onStartScan: () => void;
}

export function TargetSetupCard({ data }: { data: TargetNodeData }) {
  return (
    <div className={styles.setupNode}>
      <div className={styles.nodeHeadCoral}>
        <span>01 · Target</span>
        <span style={{ fontSize: 10 }}>Drag</span>
      </div>
      <div className={`${styles.nodeBody} nodrag`}>
        <label className={styles.field}>
          <span className={styles.fieldLabel}>Website URL (HTTP / HTTPS)</span>
          <input
            className={styles.input}
            type="url"
            placeholder="https://example.com"
            value={data.targetUrl}
            onChange={(e) => data.onUrlChange(e.target.value)}
          />
        </label>
        {data.urlError && <div className={styles.errBox}>{data.urlError}</div>}

        {data.targetUrl && (
          <button
            type="button"
            className={`${styles.btn} ${styles.btnSmall}`}
            onClick={() => data.onUrlChange("")}
          >
            Clear URL
          </button>
        )}

        <label className={styles.row} style={{ cursor: "pointer", fontSize: 11 }}>
          <input
            type="checkbox"
            checked={data.permissionConfirmed}
            onChange={(e) => data.onPermissionChange(e.target.checked)}
          />
          <span>I have permission to audit this website</span>
        </label>

        <button
          type="button"
          className={`${styles.btn} ${styles.btnSmall} ${data.hasAuth ? styles.btnCyan : styles.btnAmber}`}
          onClick={data.onOpenAccess}
        >
          {data.hasAuth ? "Credentials loaded (RAM)" : "Set Access Code / Gemma Key"}
        </button>
      </div>
    </div>
  );
}

export function DesignSetupCard({ data }: { data: DesignNodeData }) {
  const [previews, setPreviews] = useState<string[]>([]);

  useEffect(() => {
    const urls = data.files.map((f) => URL.createObjectURL(f));
    setPreviews(urls);
    return () => {
      urls.forEach((u) => URL.revokeObjectURL(u));
    };
  }, [data.files]);

  const totalMb = (data.files.reduce((sum, f) => sum + f.size, 0) / (1024 * 1024)).toFixed(2);

  return (
    <div className={styles.setupNode}>
      <div className={styles.nodeHeadAmber}>
        <span>02 · Design</span>
        <span style={{ fontSize: 10 }}>1–5 PNG/JPG</span>
      </div>
      <div className={`${styles.nodeBody} nodrag`}>
        <label className={styles.field}>
          <span className={styles.fieldLabel}>Reference Screenshots</span>
          <input
            className={styles.input}
            type="file"
            accept="image/png,image/jpeg"
            multiple
            onChange={(e) => {
              data.onAddFiles(e.target.files);
              e.target.value = "";
            }}
          />
        </label>
        <p className={styles.hint}>
          {data.files.length}/5 images · {totalMb} / 15.00 MB max (5 MB each)
        </p>
        {data.uploadError && <div className={styles.errBox}>{data.uploadError}</div>}

        {previews.length > 0 && (
          <div className={styles.previewGrid}>
            {previews.map((src, idx) => (
              <div key={`${data.files[idx]?.name ?? idx}-${idx}`} className={styles.previewTile}>
                <img
                  src={src}
                  alt={data.files[idx]?.name ?? `Design ${idx + 1}`}
                  className={styles.previewImg}
                />
                <button
                  type="button"
                  className={styles.previewRemove}
                  onClick={() => data.onRemoveFile(idx)}
                  aria-label={`Remove ${data.files[idx]?.name ?? "image"}`}
                >
                  ×
                </button>
              </div>
            ))}
          </div>
        )}

        <label className={styles.field}>
          <span className={styles.fieldLabel}>Requirements (optional, ≤ 2000)</span>
          <textarea
            className={styles.textarea}
            maxLength={2000}
            placeholder="Describe expected interactions or key flows..."
            value={data.requirements}
            onChange={(e) => data.onRequirementsChange(e.target.value)}
          />
        </label>
      </div>
    </div>
  );
}

export function ScanSetupCard({ data }: { data: ScanNodeData }) {
  return (
    <div className={styles.setupNode}>
      <div className={styles.nodeHeadCyan}>
        <span>03 · Scan</span>
        <span style={{ fontSize: 10 }}>Chromium</span>
      </div>
      <div className={`${styles.nodeBody} nodrag`}>
        <div className={styles.row}>
          <label className={styles.field} style={{ flex: 1 }}>
            <span className={styles.fieldLabel}>Section</span>
            <select
              className={styles.select}
              value={data.section}
              onChange={(e) => data.onSectionChange(e.target.value as SectionType)}
            >
              <option value="full">Full page</option>
              <option value="top">Top third</option>
              <option value="middle">Middle third</option>
              <option value="bottom">Bottom third</option>
            </select>
          </label>
          <label className={styles.field} style={{ width: 92 }}>
            <span className={styles.fieldLabel}>Offset</span>
            <input
              className={styles.input}
              type="number"
              min={0}
              value={data.batchOffset}
              onChange={(e) => data.onOffsetChange(Math.max(0, Number(e.target.value) || 0))}
            />
          </label>
        </div>

        <button
          type="button"
          className={`${styles.btn} ${styles.btnAmber}`}
          disabled={!data.canScan || data.isScanning}
          onClick={data.onStartScan}
        >
          {data.isScanning ? (
            <>
              Scanning <LoadingDots />
            </>
          ) : (
            "Start scan ↗"
          )}
        </button>

        {data.wakingServer && (
          <div className={styles.warnBox}>Backend is waking up — please wait a moment...</div>
        )}

        {data.scanJob && (
          <div className={styles.field}>
            <div className={styles.rowBetween}>
              <span className={styles.fieldLabel}>{data.scanJob.state}</span>
              <span className={styles.hint}>{data.scanJob.progress}%</span>
            </div>
            <div className={styles.progressTrack}>
              <div
                className={styles.progressFill}
                style={{ width: `${data.scanJob.progress}%` }}
              />
            </div>
            <p className={styles.hint}>{data.scanJob.stage}</p>
            {data.scanJob.waiting_for_gemma && (
              <p className={styles.hint}>
                Waiting for Gemma 4 <LoadingDots />
              </p>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

export function TargetNode({ data }: NodeProps) {
  return <TargetSetupCard data={data as TargetNodeData} />;
}

export function DesignNode({ data }: NodeProps) {
  return <DesignSetupCard data={data as DesignNodeData} />;
}

export function ScanNode({ data }: NodeProps) {
  return <ScanSetupCard data={data as ScanNodeData} />;
}
