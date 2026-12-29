"use client";

/** Animated sequential blinking dots ("." -> ".." -> "...") for background loaders. */
export function LoadingDots({ className }: { className?: string }) {
  return (
    <span className={`loading-dots${className ? ` ${className}` : ""}`} aria-hidden="true">
      <span>.</span>
      <span>.</span>
      <span>.</span>
    </span>
  );
}
