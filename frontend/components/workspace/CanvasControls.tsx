"use client";

import { useReactFlow, useViewport } from "@xyflow/react";
import {
  IconFit,
  IconMinimap,
  IconMinus,
  IconPlus,
  IconTidy,
} from "@/components/Icons";
import styles from "./workspace.module.css";

interface CanvasControlsProps {
  showMinimap: boolean;
  onToggleMinimap: () => void;
  onTidy: () => void;
  onFit?: () => void;
}

export function CanvasControls({
  showMinimap,
  onToggleMinimap,
  onTidy,
  onFit,
}: CanvasControlsProps) {
  const { zoomIn, zoomOut, fitView } = useReactFlow();
  const { zoom } = useViewport();

  return (
    <div className={styles.controlsDock} role="toolbar" aria-label="Canvas controls">
      <button
        type="button"
        className={styles.ctrlBtn}
        aria-label="Zoom in"
        title="Zoom in"
        onClick={() => zoomIn({ duration: 150 })}
      >
        <IconPlus size={16} />
      </button>

      <div className={styles.zoomLabel} aria-live="polite">
        {Math.round(zoom * 100)}%
      </div>

      <button
        type="button"
        className={styles.ctrlBtn}
        aria-label="Zoom out"
        title="Zoom out"
        onClick={() => zoomOut({ duration: 150 })}
      >
        <IconMinus size={16} />
      </button>

      <button
        type="button"
        className={styles.ctrlBtn}
        aria-label="Fit to screen"
        title="Fit to screen"
        onClick={() => (onFit ? onFit() : fitView({ padding: 0.12, duration: 220 }))}
      >
        <IconFit size={16} />
      </button>

      <button
        type="button"
        className={styles.ctrlBtn}
        aria-label="Tidy layout"
        title="Tidy layout"
        onClick={onTidy}
      >
        <IconTidy size={16} />
      </button>

      <button
        type="button"
        className={`${styles.ctrlBtn} ${showMinimap ? styles.ctrlBtnActive : ""}`}
        aria-label={showMinimap ? "Hide minimap" : "Show minimap"}
        aria-pressed={showMinimap}
        title={showMinimap ? "Hide minimap" : "Show minimap"}
        onClick={onToggleMinimap}
      >
        <IconMinimap size={16} />
      </button>
    </div>
  );
}
