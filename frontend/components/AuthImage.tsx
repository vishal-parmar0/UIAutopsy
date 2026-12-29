"use client";

import { useEffect, useState } from "react";
import { LoadingDots } from "@/components/LoadingDots";
import { fetchProtectedImageUrl } from "@/lib/api";
import type { AuthCredentials } from "@/lib/types";

// Lightweight in-memory cache so 30 canvas cards reuse loaded screenshot blobs smoothly.
const blobCache = new Map<string, string>();
const inflightCache = new Map<string, Promise<string>>();

function getCachedImageUrl(auth: AuthCredentials, runId: string, imageName: string): Promise<string> {
  const key = `${runId}:${imageName}`;
  const hit = blobCache.get(key);
  if (hit) return Promise.resolve(hit);
  const existing = inflightCache.get(key);
  if (existing) return existing;
  const p = fetchProtectedImageUrl({ auth, runId, imageName })
    .then((url) => {
      blobCache.set(key, url);
      inflightCache.delete(key);
      // Cap cache gently so long sessions never accumulate unbounded blobs.
      if (blobCache.size > 160) {
        const firstKey = blobCache.keys().next().value;
        if (firstKey) {
          const old = blobCache.get(firstKey);
          if (old) URL.revokeObjectURL(old);
          blobCache.delete(firstKey);
        }
      }
      return url;
    })
    .catch((err) => {
      inflightCache.delete(key);
      throw err;
    });
  inflightCache.set(key, p);
  return p;
}

interface AuthImageProps {
  auth: AuthCredentials | null;
  runId: string;
  imageName: string;
  alt: string;
  className?: string;
  onClick?: (src: string) => void;
}

export function AuthImage({
  auth,
  runId,
  imageName,
  alt,
  className,
  onClick,
}: AuthImageProps) {
  const cacheKey = `${runId}:${imageName}`;
  const [src, setSrc] = useState<string | null>(() => blobCache.get(cacheKey) || null);
  const [error, setError] = useState(false);

  useEffect(() => {
    let active = true;
    const hit = blobCache.get(cacheKey);
    if (hit) {
      setSrc(hit);
      setError(false);
      return;
    }
    if (!auth) {
      setSrc(null);
      setError(true);
      return;
    }
    setError(false);
    setSrc(null);

    getCachedImageUrl(auth, runId, imageName)
      .then((url) => {
        if (active) setSrc(url);
      })
      .catch(() => {
        if (active) setError(true);
      });

    return () => {
      active = false;
    };
  }, [auth, runId, imageName, cacheKey]);

  if (error) {
    return (
      <div
        className={className}
        style={{
          padding: "16px 10px",
          background: "var(--surface-container)",
          color: "var(--on-surface-variant)",
          fontSize: 11,
          textAlign: "center",
          border: "1px solid var(--outline-variant)",
          display: "grid",
          placeItems: "center",
        }}
      >
        {auth ? "No preview" : "Enter access code or key to load preview"}
      </div>
    );
  }

  if (!src) {
    return (
      <div
        className={className}
        style={{
          padding: "16px 10px",
          background: "var(--surface-container)",
          color: "var(--on-surface-variant)",
          fontSize: 11,
          textAlign: "center",
          border: "1px solid var(--outline-variant)",
          display: "grid",
          placeItems: "center",
        }}
      >
        <span>
          Loading
          <LoadingDots />
        </span>
      </div>
    );
  }

  return (
    <img
      src={src}
      alt={alt}
      className={className}
      onClick={onClick ? () => onClick(src) : undefined}
      style={onClick ? { cursor: "zoom-in" } : undefined}
      loading="lazy"
    />
  );
}
