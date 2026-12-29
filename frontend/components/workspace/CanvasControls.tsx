"use client";

import { useReactFlow, useViewport } from "@xyflow/react";
import styles from "./workspace.module.css";

interface CanvasControlsProps {
  showMinimap: boolean;
  onToggleMinimap: () => void;
  onTidy: () => void;
}

export function CanvasControls({
  showMinimap,
  onToggleMinimap,
  onTidy,
}: CanvasControlsProps) {
  const { zoomIn, zoomOut, fitView } = useReactFlow();
  const { zoom } = useViewport();

  return (
    <div className={styles.canvasControls} role="toolbar" aria-label="Canvas controls">
      <button
        type="button"
        className={`${styles.btn} ${styles.btnSmall}`}
        onClick={() => void zoomOut({ duration: 150 })}
        aria-label="Zoom out"
      >
        −
      </button>
      <span className={styles.zoomReadout}>{Math.round(zoom * 100)}%</span>
      <button
        type="button"
        className={`${styles.btn} ${styles.btnSmall}`}
        onClick={() => void zoomIn({ duration: 150 })}
        aria-label="Zoom in"
      >
        +
      </button>
      <button
        type="button"
        className={`${styles.btn} ${styles.btnSmall}`}
        onClick={() => void fitView({ padding: 0.16, duration: 180 })}
      >
        Fit
      </button>
      <button
        type="button"
        className={`${styles.btn} ${styles.btnSmall}`}
        onClick={onTidy}
      >
        Tidy
      </button>
      <button
        type="button"
        className={`${styles.btn} ${styles.btnSmall} ${showMinimap ? styles.btnAmber : ""}`}
        onClick={onToggleMinimap}
        aria-pressed={showMinimap}
      >
        Map
      </button>
    </div>
  );
}
