"use client";

import { useViewport } from "@xyflow/react";
import type { RefObject } from "react";
import styles from "./workspace.module.css";

interface DotGridLayerProps {
  litRef: RefObject<HTMLDivElement | null>;
  gap?: number;
  dotSize?: number;
}

/**
 * Synchronized dot-grid background where ONLY the dots brighten/darken under
 * the cursor (no hazy background glow), locked to React Flow's pan & zoom.
 */
export function DotGridLayer({ litRef, gap = 22, dotSize = 2.2 }: DotGridLayerProps) {
  const { x, y, zoom } = useViewport();
  const scaledGap = Math.max(8, gap * zoom);
  const radius = Math.max(0.9, (dotSize * zoom) / 2);
  const offsetX = ((x % scaledGap) + scaledGap) % scaledGap;
  const offsetY = ((y % scaledGap) + scaledGap) % scaledGap;

  const baseStyle: React.CSSProperties = {
    backgroundImage: `radial-gradient(circle ${radius}px at center, var(--dot-base) 98%, transparent 100%)`,
    backgroundSize: `${scaledGap}px ${scaledGap}px`,
    backgroundPosition: `${offsetX}px ${offsetY}px`,
  };

  const litStyle: React.CSSProperties = {
    backgroundImage: `radial-gradient(circle ${radius + 0.35}px at center, var(--dot-lit) 98%, transparent 100%)`,
    backgroundSize: `${scaledGap}px ${scaledGap}px`,
    backgroundPosition: `${offsetX}px ${offsetY}px`,
  };

  return (
    <div className={styles.dotLayerWrap} aria-hidden="true">
      <div className={styles.dotLayerBase} style={baseStyle} />
      <div ref={litRef} className={styles.dotLayerLit} style={litStyle} />
    </div>
  );
}
