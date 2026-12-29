"use client";

import type { NodeProps } from "@xyflow/react";
import type { MissingItem } from "../../lib/types";
import { IconVisibilityOff } from "../Icons";
import styles from "./workspace.module.css";

export interface MissingNodeData extends Record<string, unknown> {
  item: MissingItem;
  onSelect: (item: MissingItem) => void;
}

export function MissingCardView({ data }: { data: MissingNodeData }) {
  const { item, onSelect } = data;
  return (
    <article
      className={styles.missingNode}
      onClick={() => onSelect(item)}
      role="button"
      tabIndex={0}
      onKeyDown={(e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          onSelect(item);
        }
      }}
    >
      <div className={styles.rowBetween}>
        <strong style={{ fontSize: 12 }}>{item.name}</strong>
        <span className={`${styles.badge} ${styles.badgeNotFound}`}>
          <IconVisibilityOff size={10} /> Missing
        </span>
      </div>
      <p className={styles.hint}>{item.role}{item.location ? ` · ${item.location}` : ""}</p>
      {item.reason && <p className={styles.hint}>{item.reason}</p>}
    </article>
  );
}

export function MissingNode({ data }: NodeProps) {
  return <MissingCardView data={data as MissingNodeData} />;
}
