"use client";

import Link from "next/link";
import { useRef } from "react";
import type { Node, NodeProps } from "@xyflow/react";
import {
  IconCheckCircle,
  IconClose,
  IconInfo,
  IconRadar,
  IconShield,
  IconUpload,
} from "@/components/Icons";
import { LoadingDots } from "@/components/LoadingDots";
import type { PageSection } from "@/lib/types";
import styles from "./workspace.module.css";

export interface SetupTargetData extends Record<string, unknown> {
  url: string;
  requirements: string;
  section: PageSection;
  batchOffset: number;
  onUrlChange: (v: string) => void;
  onRequirementsChange: (v: string) => void;
  onSectionChange: (v: PageSection) => void;
  onBatchOffsetChange: (v: number) => void;
}

export function SetupTargetNode({ data }: NodeProps<Node<SetupTargetData>>) {
  return (
    <div className={styles.miniSetupCard}>
      <div className={`${styles.miniCardHead} setup-drag-handle`}>
        <span className={styles.miniCardNum}>01</span>
        <span className={styles.miniCardTitle}>TARGET & SCOPE</span>
      </div>
      <div className={`${styles.miniCardBody} nodrag nowheel`}>
        <label className={styles.miniField}>
          <span>App URL</span>
          <input
            type="url"
            className={styles.miniInput}
            value={data.url}
            onChange={(e) => data.onUrlChange(e.target.value)}
            placeholder="https://your-app.vercel.app"
          />
        </label>
        <div className={styles.miniRow2}>
          <label className={styles.miniField}>
            <span>Page section</span>
            <select
              className={styles.miniSelect}
              value={data.section}
              onChange={(e) => data.onSectionChange(e.target.value as PageSection)}
              aria-label="Page section to scan"
            >
              <option value="full">Full page</option>
              <option value="top">Top (0–33%)</option>
              <option value="middle">Middle (33–67%)</option>
              <option value="bottom">Bottom (67–100%)</option>
            </select>
          </label>
          <label className={styles.miniField}>
            <span>Control batch</span>
            <select
              className={styles.miniSelect}
              value={data.batchOffset}
              onChange={(e) => data.onBatchOffsetChange(Number(e.target.value))}
              aria-label="Control batch range"
            >
              <option value={0}>1–30</option>
              <option value={30}>31–60</option>
              <option value={60}>61–90</option>
              <option value={90}>91–120</option>
            </select>
          </label>
        </div>
        <label className={styles.miniField}>
          <span>Requirements ({data.requirements.length}/2000)</span>
          <textarea
            className={styles.miniTextarea}
            maxLength={2000}
            value={data.requirements}
            onChange={(e) => data.onRequirementsChange(e.target.value)}
            placeholder="Optional: what should buttons do?"
          />
        </label>
      </div>
    </div>
  );
}

export interface SetupDesignData extends Record<string, unknown> {
  designFiles: File[];
  designPreviews: string[];
  onAddFiles: (files: FileList | null) => void;
  onRemoveFile: (index: number) => void;
}

export function SetupDesignNode({ data }: NodeProps<Node<SetupDesignData>>) {
  const inputRef = useRef<HTMLInputElement | null>(null);
  const count = data.designFiles.length;
  return (
    <div className={styles.miniSetupCard}>
      <div className={`${styles.miniCardHead} setup-drag-handle`}>
        <span className={`${styles.miniCardNum} ${styles.miniCardNumCyan}`}>02</span>
        <span className={styles.miniCardTitle}>DESIGN SCREENS</span>
        {count > 0 && (
          <span className={styles.loadedBadge}>
            <IconCheckCircle size={11} />
            {count}/5
          </span>
        )}
      </div>
      <div className={`${styles.miniCardBody} nodrag nowheel`}>
        <div
          className={`${styles.miniDrop} dither-cyan`}
          role="button"
          tabIndex={0}
          onClick={() => inputRef.current?.click()}
          onKeyDown={(e) => {
            if (e.key === "Enter" || e.key === " ") {
              e.preventDefault();
              inputRef.current?.click();
            }
          }}
          onDragOver={(e) => e.preventDefault()}
          onDrop={(e) => {
            e.preventDefault();
            data.onAddFiles(e.dataTransfer.files);
          }}
        >
          <input
            ref={inputRef}
            type="file"
            multiple
            accept="image/png,image/jpeg"
            style={{ display: "none" }}
            onChange={(e) => {
              data.onAddFiles(e.target.files);
              e.target.value = "";
            }}
          />
          {count > 0 ? (
            <div className={styles.thumbStrip} onClick={(e) => e.stopPropagation()}>
              {data.designFiles.map((file, idx) => (
                <div key={`${file.name}-${idx}`} className={styles.thumbChip}>
                  <img
                    src={data.designPreviews[idx]}
                    alt={`Design section ${idx + 1}: ${file.name}`}
                    className={styles.thumbChipImg}
                  />
                  <span className={styles.thumbChipLabel}>S{idx + 1}</span>
                  <button
                    type="button"
                    className={styles.thumbChipDel}
                    aria-label={`Remove ${file.name}`}
                    onClick={() => data.onRemoveFile(idx)}
                  >
                    <IconClose size={10} />
                  </button>
                </div>
              ))}
            </div>
          ) : (
            <div className={styles.miniDropInner}>
              <IconUpload size={20} />
              <strong>Drop 1–5 PNG / JPEG</strong>
              <span>Section shots or full page · max 5 MB each</span>
            </div>
          )}
        </div>
        <button
          type="button"
          className={styles.miniGhostBtn}
          disabled={count >= 5}
          onClick={() => inputRef.current?.click()}
        >
          <IconUpload size={13} />
          {count === 0 ? "Choose images (up to 5)" : count >= 5 ? "Max 5 images loaded" : `Add section (${count}/5)`}
        </button>
      </div>
    </div>
  );
}

export interface SetupScanData extends Record<string, unknown> {
  permissionChecked: boolean;
  loading: boolean;
  gemmaModel: string;
  browserReady: boolean;
  errorMsg: string | null;
  showSampleLink?: boolean;
  onPermissionChange: (v: boolean) => void;
  onScan: () => void;
}

export function SetupScanNode({ data }: NodeProps<Node<SetupScanData>>) {
  return (
    <div className={styles.miniSetupCard}>
      <div className={`${styles.miniCardHead} setup-drag-handle`}>
        <span className={`${styles.miniCardNum} ${styles.miniCardNumViolet}`}>03</span>
        <span className={styles.miniCardTitle}>PERMISSION & SCAN</span>
      </div>
      <div className={`${styles.miniCardBody} nodrag nowheel`}>
        <div className={styles.miniStatusRow}>
          <span className={styles.miniMetaTag}>
            <IconShield size={12} />
            {data.browserReady ? (
              "Chromium ready"
            ) : (
              <>
                Connecting
                <LoadingDots />
              </>
            )}
          </span>
          <span className={styles.miniMetaTag}>{data.gemmaModel}</span>
        </div>

        <label className={styles.miniPerm}>
          <input
            type="checkbox"
            className={styles.cardCheckbox}
            checked={data.permissionChecked}
            onChange={(e) => data.onPermissionChange(e.target.checked)}
          />
          <span>I own this app or have permission to test it.</span>
        </label>

        <div className={styles.miniNotice}>
          <IconInfo size={13} />
          <span>No personal data. Deleted after 1 hour.</span>
        </div>

        {data.errorMsg && (
          <div className={styles.miniError} role="alert" style={{ display: "flex", flexDirection: "column", gap: 6 }}>
            <span>{data.errorMsg}</span>
            {data.showSampleLink && (
              <Link href="/sample" className={styles.sampleInlineLink}>
                View sample report →
              </Link>
            )}
          </div>
        )}

        <button
          type="button"
          className={styles.scanPrimaryBtn}
          disabled={data.loading}
          onClick={data.onScan}
        >
          <IconRadar size={15} />
          {data.loading ? (
            <>
              Scanning
              <LoadingDots />
            </>
          ) : (
            "Scan page"
          )}
        </button>

        <Link href="/sample" className={styles.sampleCardLink}>
          View sample report (no key needed) →
        </Link>
      </div>
    </div>
  );
}
