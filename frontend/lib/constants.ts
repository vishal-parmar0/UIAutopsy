/** Shared frontend constants aligned with backend/app/config.py and docs/. */

const RAW_API_URL =
  process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export const API_BASE_URL = RAW_API_URL.replace(/\/+$/, "");

export const STORAGE_KEYS = {
  theme: "uiautopsy_theme_v1",
  history: "uiautopsy_history_v1",
} as const;

export const POLL_INTERVALS_MS = {
  scanInitialDelay: 350,
  scanPoll: 600,
  auditPoll: 1500,
  healthSlowNotice: 2500,
} as const;

export const LIMITS = {
  maxUrlLength: 2048,
  maxRequirementsLength: 2000,
  maxNoteLength: 2000,
  maxChatMessageLength: 2000,
  maxChatHistoryTurns: 8,
  maxDesignImages: 5,
  maxExtraImages: 2,
  maxImageBytes: 5 * 1024 * 1024,
  maxDesignTotalBytes: 15 * 1024 * 1024,
  maxCodeFiles: 3,
  maxCodeFileBytes: 100 * 1024,
  maxControlsPerBatch: 30,
  maxSetupSteps: 6,
  maxHistorySnapshots: 15,
  historyTtlMs: 3600 * 1000,
  imageCacheEntries: 160,
} as const;

export const ALLOWED_CODE_EXTENSIONS = [
  ".html",
  ".htm",
  ".css",
  ".scss",
  ".js",
  ".jsx",
  ".mjs",
  ".cjs",
  ".ts",
  ".tsx",
  ".json",
  ".py",
  ".vue",
  ".svelte",
  ".md",
  ".txt",
] as const;

export const ALLOWED_GEMMA_MODELS = [
  "gemma-4-26b-a4b-it",
  "gemma-4-31b-it",
] as const;
