"use client";

import { useEffect } from "react";
import { IconClose } from "../Icons";
import styles from "./workspace.module.css";

interface LightboxProps {
  src: string;
  alt: string;
  onClose: () => void;
}

export function Lightbox({ src, alt, onClose }: LightboxProps) {
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [onClose]);

  return (
    <div
      className={styles.backdrop}
      role="dialog"
      aria-modal="true"
      aria-label={alt}
      onClick={onClose}
    >
      <div className={styles.lightboxInner} onClick={(e) => e.stopPropagation()}>
        <div className={styles.panelHead}>
          <span className={styles.panelTitle} style={{ fontSize: 13 }}>
            {alt}
          </span>
          <button
            type="button"
            className={`${styles.btn} ${styles.btnSmall}`}
            onClick={onClose}
            aria-label="Close screenshot preview"
          >
            <IconClose size={14} />
          </button>
        </div>
        <img src={src} alt={alt} className={styles.lightboxImg} />
      </div>
    </div>
  );
}
