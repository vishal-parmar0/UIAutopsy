/**
 * Ephemeral browser session history (uiautopsy_history_v1).
 * Max 15 entries, 1-hour TTL, NEVER persists access codes or Gemma API keys.
 */

import type { HistoryEntry } from "./types";

export const HISTORY_STORAGE_KEY = "uiautopsy_history_v1";
export const HISTORY_MAX_ENTRIES = 15;
export const HISTORY_TTL_MS = 3_600_000;

function isSafeEntry(raw: unknown): raw is HistoryEntry {
  if (typeof raw !== "object" || raw === null) return false;
  const item = raw as Record<string, unknown>;
  return (
    typeof item.id === "string" &&
    typeof item.savedAt === "number" &&
    typeof item.url === "string" &&
    typeof item.scanId === "string" &&
    typeof item.summary === "string" &&
    typeof item.totals === "object" &&
    Array.isArray(item.results) &&
    Array.isArray(item.controls)
  );
}

export function pruneHistoryEntries(
  entries: HistoryEntry[],
  nowMs: number = Date.now()
): HistoryEntry[] {
  const cutoff = nowMs - HISTORY_TTL_MS;
  return entries
    .filter((entry) => entry.savedAt > cutoff)
    .sort((a, b) => b.savedAt - a.savedAt)
    .slice(0, HISTORY_MAX_ENTRIES);
}

export function loadHistory(nowMs: number = Date.now()): HistoryEntry[] {
  if (typeof window === "undefined") return [];
  try {
    const raw = window.localStorage.getItem(HISTORY_STORAGE_KEY);
    if (!raw) return [];
    const parsed: unknown = JSON.parse(raw);
    if (!Array.isArray(parsed)) return [];
    const valid = parsed.filter(isSafeEntry);
    const pruned = pruneHistoryEntries(valid, nowMs);
    if (pruned.length !== parsed.length) {
      window.localStorage.setItem(HISTORY_STORAGE_KEY, JSON.stringify(pruned));
    }
    return pruned;
  } catch {
    return [];
  }
}

export function saveHistoryEntry(
  entry: HistoryEntry,
  nowMs: number = Date.now()
): HistoryEntry[] {
  const current = loadHistory(nowMs);
  // Explicitly copy only safe snapshot fields (guarantees credentials are never stored).
  const safe: HistoryEntry = {
    id: entry.id,
    savedAt: nowMs,
    url: entry.url,
    pageTitle: entry.pageTitle,
    summary: entry.summary,
    auditId: entry.auditId,
    scanId: entry.scanId,
    totals: entry.totals,
    results: entry.results,
    controls: entry.controls,
    missing: entry.missing,
  };
  const next = pruneHistoryEntries(
    [safe, ...current.filter((item) => item.id !== safe.id)],
    nowMs
  );
  if (typeof window !== "undefined") {
    try {
      window.localStorage.setItem(HISTORY_STORAGE_KEY, JSON.stringify(next));
    } catch {
      // Ignore storage quota errors gracefully.
    }
  }
  return next;
}

export function deleteHistoryEntry(id: string, nowMs: number = Date.now()): HistoryEntry[] {
  const next = pruneHistoryEntries(
    loadHistory(nowMs).filter((item) => item.id !== id),
    nowMs
  );
  if (typeof window !== "undefined") {
    try {
      window.localStorage.setItem(HISTORY_STORAGE_KEY, JSON.stringify(next));
    } catch {
      // Ignore.
    }
  }
  return next;
}

export function clearHistory(): HistoryEntry[] {
  if (typeof window !== "undefined") {
    try {
      window.localStorage.removeItem(HISTORY_STORAGE_KEY);
    } catch {
      // Ignore.
    }
  }
  return [];
}
