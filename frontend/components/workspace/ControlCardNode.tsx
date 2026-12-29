"use client";

import type { NodeProps } from "@xyflow/react";
import type { AuditResult, AuthCredentials, Control, Plan, VerdictStatus } from "../../lib/types";
import { AuthImage } from "../AuthImage";
import {
  IconCancel,
  IconCheckCircle,
  IconHelp,
  IconVisibilityOff,
} from "../Icons";
import styles from "./workspace.module.css";

export interface ControlCardData extends Record<string, unknown> {
  control: Control;
  plan?: Plan;
  result?: AuditResult;
  auditId?: string | null;
  auth: AuthCredentials;
  checked: boolean;
  selected: boolean;
  custom: boolean;
  testing: boolean;
  onToggleCheck: (id: number) => void;
  onSelect: (id: number) => void;
  onLightbox: (src: string, alt: string) => void;
}

export function VerdictPill({ status }: { status: VerdictStatus }) {
  if (status === "works") {
    return (
      <span className={`${styles.badge} ${styles.badgeWorks}`}>
        <IconCheckCircle size={11} /> Works
      </span>
    );
  }
  if (status === "broken") {
    return (
      <span className={`${styles.badge} ${styles.badgeBroken}`}>
        <IconCancel size={11} /> Broken
      </span>
    );
  }
  if (status === "not_found" || status === "missing") {
    return (
      <span className={`${styles.badge} ${styles.badgeNotFound}`}>
        <IconVisibilityOff size={11} /> {status === "missing" ? "Missing" : "Not found"}
      </span>
    );
  }
  return (
    <span className={`${styles.badge} ${styles.badgeUnclear}`}>
      <IconHelp size={11} /> Unclear
    </span>
  );
}

export function ControlCardView({ data }: { data: ControlCardData }) {
  const {
    control,
    plan,
    result,
    auditId,
    auth,
    checked,
    selected,
    custom,
    testing,
    onToggleCheck,
    onSelect,
    onLightbox,
  } = data;

  const status = result?.deterministic_verdict.status;
  const cardClasses = [
    styles.controlCard,
    selected ? styles.controlCardSelected : "",
    testing ? styles.controlCardTesting : "",
    status === "works" ? styles.controlCardWorks : "",
    status === "broken" ? styles.controlCardBroken : "",
    status === "unclear" ? styles.controlCardUnclear : "",
  ]
    .filter(Boolean)
    .join(" ");

  return (
    <article
      className={cardClasses}
      onClick={() => onSelect(control.id)}
      role="button"
      tabIndex={0}
      onKeyDown={(e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          onSelect(control.id);
        }
      }}
      aria-label={`Inspect control #${control.id} ${control.name}`}
    >
      <div className={styles.controlCardHead}>
        <div className={styles.row} style={{ flexWrap: "nowrap", alignItems: "flex-start" }}>
          <input
            type="checkbox"
            className="nodrag"
            checked={checked}
            onClick={(e) => e.stopPropagation()}
            onChange={() => onToggleCheck(control.id)}
            aria-label={`Select control #${control.id} for audit`}
          />
          <div>
            <div className={styles.controlTitle}>
              <span className={styles.hint}>#{String(control.id).padStart(2, "0")} </span>
              {control.name}
            </div>
            <div className={styles.hint}>
              {control.role} · {Math.round(control.box.w)}×{Math.round(control.box.h)}
            </div>
          </div>
        </div>
        {status && <VerdictPill status={status} />}
      </div>

      <div className={styles.badgeRow}>
        {control.disabled && <span className={styles.badge}>Disabled</span>}
        {plan?.risky && <span className={`${styles.badge} ${styles.badgeRisky}`}>Risky</span>}
        {custom && <span className={`${styles.badge} ${styles.badgeCustom}`}>Custom</span>}
        {result && <span className={styles.badge}>CODE</span>}
        {result?.ai_assessment?.status === "completed" && (
          <span className={`${styles.badge} ${styles.badgeAi}`}>AI</span>
        )}
        {result?.needs_review && (
          <span className={`${styles.badge} ${styles.badgeRisky}`}>Review</span>
        )}
        {testing && <span className={`${styles.badge} ${styles.badgeRisky}`}>Testing...</span>}
      </div>

      {auditId && (result?.before_image || result?.after_image) && (
        <div
          className={`${styles.thumbPair} nodrag`}
          onClick={(e) => e.stopPropagation()}
        >
          <AuthImage
            runId={auditId}
            imageName={result.before_image}
            auth={auth}
            alt={`#${control.id} ${control.name} before`}
            className={styles.thumbImg}
            onClick={onLightbox}
          />
          <AuthImage
            runId={auditId}
            imageName={result.after_image}
            auth={auth}
            alt={`#${control.id} ${control.name} after`}
            className={styles.thumbImg}
            onClick={onLightbox}
          />
        </div>
      )}
    </article>
  );
}

export function ControlCardNode({ data }: NodeProps) {
  return <ControlCardView data={data as ControlCardData} />;
}
