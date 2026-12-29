export function LoadingDots({ className }: { className?: string }) {
  return (
    <span
      className={className ? `loading-dots ${className}` : "loading-dots"}
      aria-hidden="true"
    >
      <span>.</span>
      <span>.</span>
      <span>.</span>
    </span>
  );
}
