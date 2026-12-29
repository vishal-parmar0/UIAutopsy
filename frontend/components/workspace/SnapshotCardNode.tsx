"use client";

import type { NodeProps } from "@xyflow/react";
import { useState } from "react";
import type { AuthCredentials, ScanResponse } from "../../lib/types";
import { AuthImage } from "../AuthImage";
import styles from "./workspace.module.css";

export interface SnapshotNodeData extends Record<string, unknown> {
  scan: ScanResponse;
  auth: AuthCredentials;
  onLightbox: (src: string, alt: string) => void;
}

export function SnapshotCardView({ data }: { data: SnapshotNodeData }) {
  const { scan, auth, onLightbox } = data;
  const slices =
    scan.slice_images.length > 0
      ? scan.slice_images
      : scan.screenshot_image
        ? [{ label: "Top", y_offset: 0, image: scan.screenshot_image }]
        : [];
  const [activeIdx, setActiveIdx] = useState(0);
  const current = slices[activeIdx] ?? slices[0];

  const startNum = scan.total_available_controls > 0 ? scan.batch_offset + 1 : 0;
  const endNum =
    scan.total_available_controls > 0
      ? Math.min(scan.total_available_controls, scan.batch_offset + scan.controls.length)
      : 0;

  return (
    <div className={styles.snapshotNode}>
      <div className={styles.nodeHeadViolet}>
        <span>Page Snapshot</span>
        <span style={{ fontSize: 10 }}>
          {scan.total_available_controls > 0
            ? `${startNum}–${endNum} / ${scan.total_available_controls}`
            : "0 / 0"}
        </span>
      </div>
      <div className={`${styles.nodeBody} nodrag`}>
        {slices.length > 1 && (
          <div className={styles.row}>
            {slices.map((slc, idx) => (
              <button
                key={`${slc.label}-${slc.y_offset}`}
                type="button"
                className={`${styles.pill} ${idx === activeIdx ? styles.pillActive : ""}`}
                onClick={() => setActiveIdx(idx)}
              >
                {slc.label}
              </button>
            ))}
          </div>
        )}

        {current ? (
          <AuthImage
            runId={scan.scan_id}
            imageName={current.image}
            auth={auth}
            alt={`${scan.page_title || scan.url} — ${current.label} slice`}
            className={styles.sliceImg}
            onClick={onLightbox}
          />
        ) : (
          <div className={styles.sliceImg} style={{ display: "flex", alignItems: "center", justifyContent: "center" }}>
            No snapshot image captured
          </div>
        )}

        <div className={styles.rowBetween}>
          <span className={styles.hint}>
            {scan.viewport_width}×{scan.viewport_height} · page h={scan.page_height}px
          </span>
          <span className={styles.badge}>
            {scan.gemma_available ? "Gemma 4 plan" : "Code fallback plan"}
          </span>
        </div>
        {scan.warning && <div className={styles.warnBox}>{scan.warning}</div>}
      </div>
    </div>
  );
}

export function SnapshotCardNode({ data }: NodeProps) {
  return <SnapshotCardView data={data as SnapshotNodeData} />;
}
