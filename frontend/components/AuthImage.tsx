"use client";

import { useEffect, useState } from "react";
import { fetchProtectedImageUrl } from "../lib/api";
import type { AuthCredentials } from "../lib/types";

interface AuthImageProps {
  runId: string;
  imageName: string | null | undefined;
  auth: AuthCredentials;
  alt: string;
  className?: string;
  onClick?: (objectUrl: string, alt: string) => void;
}

export function AuthImage({
  runId,
  imageName,
  auth,
  alt,
  className,
  onClick,
}: AuthImageProps) {
  const [src, setSrc] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!imageName || !auth.value.trim()) {
      setSrc(null);
      setError(imageName ? "Auth required" : null);
      return;
    }

    let cancelled = false;
    setError(null);

    fetchProtectedImageUrl(runId, imageName, auth)
      .then((objectUrl) => {
        if (!cancelled) setSrc(objectUrl);
      })
      .catch(() => {
        if (!cancelled) {
          setSrc(null);
          setError("Screenshot unavailable");
        }
      });

    return () => {
      cancelled = true;
    };
  }, [runId, imageName, auth.mode, auth.value]);

  if (!imageName) {
    return (
      <div className={className} role="img" aria-label={alt}>
        No screenshot captured
      </div>
    );
  }

  if (error) {
    return (
      <div className={className} role="img" aria-label={alt}>
        {error}
      </div>
    );
  }

  if (!src) {
    return (
      <div className={className} aria-busy="true">
        Loading screenshot...
      </div>
    );
  }

  if (onClick) {
    return (
      <button
        type="button"
        onClick={() => onClick(src, alt)}
        style={{
          padding: 0,
          border: "none",
          background: "transparent",
          cursor: "zoom-in",
          display: "block",
          width: "100%",
        }}
        aria-label={`Enlarge ${alt}`}
      >
        <img src={src} alt={alt} className={className} />
      </button>
    );
  }

  return <img src={src} alt={alt} className={className} />;
}
