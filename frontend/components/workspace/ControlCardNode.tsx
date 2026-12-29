"use client";

import { memo, useState } from "react";
import type { Node, NodeProps } from "@xyflow/react";
import { AuthImage } from "@/components/AuthImage";
import {
  IconCancel,
  IconCheckCircle,
  IconClick,
  IconClock,
  IconHelp,
  IconHourglass,
  IconVisibilityOff,
} from "@/components/Icons";
import type { AuthCredentials, Control, PageSlice, Plan, Result } from "@/lib/types";
import styles from "./workspace.module.css";

export type CardStatus = "waiting" | "skipped" | "testing" | "works" | "broken" | "unclear" | "missing";

export interface ControlCardData extends Record<string, unknown> {
  kind: "control" | "missing";
  control?: Control;
  missingLabel?: string;
  plan?: Plan;
  result?: Result;
  hasCustomExpected?: boolean;
  status: CardStatus;
  checked: boolean;
  canToggle: boolean;
  selected: boolean;
  dimmed: boolean;
  highlighted: boolean;
  auth: AuthCredentials | null;
  auditId: string | null;
  onToggleCheck: (id: number) => void;
  onSelect: (id: number | null, missingLabel?: string) => void;
}

export function StatusPill({ status }: { status: CardStatus }) {
  switch (status) {
    case "works":
      return (
        <span className={`${styles.cStatus} ${styles.cStatusWorks}`}>
          <IconCheckCircle size={12} />
          Works
        </span>
      );
    case "broken":
      return (
        <span className={`${styles.cStatus} ${styles.cStatusBroken}`}>
          <IconCancel size={12} />
          Broken
        </span>
      );
    case "unclear":
      return (
        <span className={`${styles.cStatus} ${styles.cStatusUnclear}`}>
          <IconHelp size={12} />
          Unclear
        </span>
      );
    case "testing":
      return (
        <span className={`${styles.cStatus} ${styles.cStatusTesting}`}>
          <IconHourglass size={12} />
          Testing
        </span>
      );
    case "missing":
      return (
        <span className={`${styles.cStatus} ${styles.cStatusMissing}`}>
          <IconVisibilityOff size={12} />
          Not found
        </span>
      );
    case "skipped":
      return (
        <span className={`${styles.cStatus} ${styles.cStatusWaiting}`}>
          <IconVisibilityOff size={12} />
          Skipped
        </span>
      );
    default:
      return (
        <span className={`${styles.cStatus} ${styles.cStatusWaiting}`}>
          <IconClock size={12} />
          Waiting
        </span>
      );
  }
}

function ControlCardNodeInner({ data }: NodeProps<Node<ControlCardData>>) {
  const isMissing = data.kind === "missing";
  const ctrl = data.control;
  const res = data.result;
  const hasBefore = Boolean(res?.before_image && data.auditId);
  const hasAfter = Boolean(res?.after_image && data.auditId);
  const hasPair = hasBefore && hasAfter;
  const singlePreview = res?.after_image || res?.before_image || null;

  const stateClass =
    data.status === "broken"
      ? styles.ctrlCardBroken
      : data.status === "testing"
      ? styles.ctrlCardTesting
      : data.status === "works"
      ? styles.ctrlCardWorks
      : isMissing
      ? styles.ctrlCardMissing
      : "";

  return (
    <div
      role="button"
      tabIndex={0}
      onClick={() => {
        if (isMissing) data.onSelect(null, data.missingLabel);
        else if (ctrl) data.onSelect(ctrl.id);
      }}
      onKeyDown={(e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          if (isMissing) data.onSelect(null, data.missingLabel);
          else if (ctrl) data.onSelect(ctrl.id);
        }
      }}
      className={[
        styles.ctrlCard,
        stateClass,
        data.selected ? styles.ctrlCardSelected : "",
        data.highlighted ? styles.ctrlCardHighlight : "",
        data.dimmed ? styles.ctrlCardDimmed : "",
      ].join(" ")}
      aria-label={
        isMissing
          ? `Missing design control: ${data.missingLabel || "Unknown"}`
          : `Control ${ctrl?.id}: ${ctrl?.name}, status ${data.status}`
      }
    >
      {data.status === "testing" && (
        <div className={styles.testingOrbit} aria-hidden="true" />
      )}
      <div className={styles.ctrlCardTop}>
        <div className={styles.ctrlCardTopLeft}>
          {!isMissing && ctrl && (
            <label
              className={`nodrag ${styles.cardCheckToggle} ${data.checked ? styles.cardCheckToggleOn : ""} ${!data.canToggle ? styles.cardCheckToggleDisabled : ""}`}
              onClick={(e) => e.stopPropagation()}
              title={
                !data.canToggle
                  ? `Control #${ctrl.id}`
                  : data.checked
                  ? `Selected for audit — click to skip #${ctrl.id}`
                  : `Skipped — click to include #${ctrl.id} in audit`
              }
            >
              <input
                type="checkbox"
                className={styles.cardCheckboxBig}
                checked={data.checked}
                disabled={!data.canToggle}
                onChange={() => data.onToggleCheck(ctrl.id)}
                aria-label={`Include ${ctrl.name} in audit`}
              />
              <span className={styles.cardIdTag}>#{String(ctrl.id).padStart(2, "0")}</span>
            </label>
          )}
          {isMissing && <span className={styles.cardIdTag}>DESIGN</span>}
        </div>
        <span className={styles.cardRolePill}>{isMissing ? "missing" : ctrl?.role || "control"}</span>
      </div>

      <div className={styles.ctrlCardName}>
        {isMissing ? data.missingLabel || "Missing control" : ctrl?.name || "Unnamed control"}
      </div>

      <div className={styles.ctrlCardThumb}>
        {!isMissing && hasPair && data.auditId && res?.before_image && res?.after_image ? (
          <div className={styles.splitThumb}>
            <div className={styles.splitPane}>
              <AuthImage
                auth={data.auth}
                runId={data.auditId}
                imageName={res.before_image}
                alt={`Before screenshot for ${ctrl?.name || "control"}`}
                className={styles.ctrlCardThumbImg}
              />
              <span className={styles.splitTag}>BEFORE</span>
            </div>
            <div className={`${styles.splitPane} ${data.status === "broken" ? styles.splitPaneBroken : data.status === "works" ? styles.splitPaneWorks : ""}`}>
              <AuthImage
                auth={data.auth}
                runId={data.auditId}
                imageName={res.after_image}
                alt={`After screenshot for ${ctrl?.name || "control"}`}
                className={styles.ctrlCardThumbImg}
              />
              <span className={styles.splitTag}>AFTER</span>
            </div>
          </div>
        ) : !isMissing && singlePreview && data.auditId ? (
          <AuthImage
            auth={data.auth}
            runId={data.auditId}
            imageName={singlePreview}
            alt={`Thumbnail for ${ctrl?.name || "control"}`}
            className={styles.ctrlCardThumbImg}
          />
        ) : isMissing ? (
          <div className={styles.ctrlCardPlaceholder}>
            <IconVisibilityOff size={18} />
            <span>Absent from live page</span>
          </div>
        ) : (
          <div className={styles.ctrlCardPlaceholder}>
            <IconClick size={16} />
            <span>
              {ctrl ? `${Math.round(ctrl.box.w)}×${Math.round(ctrl.box.h)}px` : "Ready"}
              {data.plan?.setup_steps?.length ? ` · ${data.plan.setup_steps.length} setup` : ""}
            </span>
          </div>
        )}
      </div>

      <div className={styles.ctrlCardFoot}>
        <StatusPill status={data.status} />
        <div className={styles.ctrlCardTags}>
          {data.hasCustomExpected && <span className={styles.microTagAmber}>Custom</span>}
          {data.plan?.risky && !res && <span className={styles.microTagAmber}>Risky</span>}
          {res && <span className={styles.microTag}>{res.decided_by === "code" ? "Code" : "AI"}</span>}
        </div>
      </div>
    </div>
  );
}

export const ControlCardNode = memo(ControlCardNodeInner);

export interface SnapshotCardData extends Record<string, unknown> {
  auth: AuthCredentials | null;
  scanId: string;
  imageName: string;
  slices?: PageSlice[];
  count: number;
  omitted: number;
  totalAvailable?: number;
  batchOffset?: number;
  pageTitle: string;
  onEnlarge: (src: string) => void;
}

function SnapshotCardNodeInner({ data }: NodeProps<Node<SnapshotCardData>>) {
  const [sliceIdx, setSliceIdx] = useState(0);
  const slices = data.slices && data.slices.length > 0 ? data.slices : [];
  const safeIdx = slices.length > 0 ? Math.min(sliceIdx, slices.length - 1) : 0;
  const activeImage = slices[safeIdx]?.image || data.imageName;
  const activeLabel = slices[safeIdx]?.label || "Top";
  const rangeText =
    data.count > 0 && data.totalAvailable && data.totalAvailable > data.count
      ? `${(data.batchOffset || 0) + 1}–${(data.batchOffset || 0) + data.count}/${data.totalAvailable}`
      : `${data.count} found${data.omitted > 0 ? ` (+${data.omitted})` : ""}`;

  return (
    <div className={styles.snapshotCard}>
      <div className={styles.snapshotBar}>
        <span>PAGE SNAPSHOT · {activeLabel.toUpperCase()}</span>
        <span style={{ color: "var(--cyan)" }}>{rangeText}</span>
      </div>
      {slices.length > 1 && (
        <div className={`${styles.sliceTabs} nodrag`} role="tablist" aria-label="Captured page slices">
          {slices.map((sl, idx) => (
            <button
              key={`${sl.label}-${idx}`}
              type="button"
              role="tab"
              aria-selected={idx === safeIdx}
              className={`${styles.sliceTabBtn} ${idx === safeIdx ? styles.sliceTabActive : ""}`}
              onClick={() => setSliceIdx(idx)}
            >
              {sl.label}
            </button>
          ))}
        </div>
      )}
      <div className={styles.snapshotBody}>
        <AuthImage
          auth={data.auth}
          runId={data.scanId}
          imageName={activeImage}
          alt={`Captured page snapshot (${activeLabel}) with numbered overlays`}
          className={styles.snapshotImg}
          onClick={data.onEnlarge}
        />
        <div className={styles.snapshotMeta}>
          {data.pageTitle || "Click screenshot to enlarge"}
        </div>
      </div>
    </div>
  );
}

export const SnapshotCardNode = memo(SnapshotCardNodeInner);
