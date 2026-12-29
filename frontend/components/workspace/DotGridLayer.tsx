"use client";

import { useViewport } from "@xyflow/react";
import type { RefObject } from "react";
import styles from "./workspace.module.css";

interface DotGridLayerProps {
  litRef?: RefObject<HTMLDivElement | null>;
  gap?: number;
  dotSize?: number;
}

/**
 * Synchronized React Flow halftone dot grid locked to pan & zoom.
 * When litRef is attached, pointer movement masks a subtle cursor-lit layer.
 */
export function DotGridLayer({ litRef, gap = 22, dotSize = 2.2 }: DotGridLayerProps) {
  const { x, y, zoom } = useViewport();
  const scaledGap = Math.max(10, gap * zoom);
  const scaledDot = Math.max(1, dotSize * zoom);
  const bgPos = `${x % scaledGap}px ${y % scaledGap}px`;

  return (
    <div className={styles.dotLayer} aria-hidden="true">
      <div
        style={{
          position: "absolute",
          inset: 0,
          backgroundImage: `radial-gradient(var(--dot-base) ${scaledDot / 2}px, transparent ${scaledDot / 2 + 0.5}px)`,
          backgroundSize: `${scaledGap}px ${scaledGap}px`,
          backgroundPosition: bgPos,
        }}
      />
      <div
        ref={litRef}
        style={{
          position: "absolute",
          inset: 0,
          backgroundImage: `radial-gradient(var(--dot-lit) ${scaledDot / 2}px, transparent ${scaledDot / 2 + 0.5}px)`,
          backgroundSize: `${scaledGap}px ${scaledGap}px`,
          backgroundPosition: bgPos,
          opacity: 0.45,
          WebkitMaskImage:
            "radial-gradient(circle 180px at var(--mx, -400px) var(--my, -400px), #000 0%, transparent 100%)",
          maskImage:
            "radial-gradient(circle 180px at var(--mx, -400px) var(--my, -400px), #000 0%, transparent 100%)",
        }}
      />
    </div>
  );
}
