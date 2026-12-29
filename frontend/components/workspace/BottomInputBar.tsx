"use client";

import Link from "next/link";
import { useRef, useState } from "react";
import { ApiError, sendChatMessage, shouldShowSampleLink } from "../../lib/api";
import type { AuthCredentials, ChatMessage, ChatTurn } from "../../lib/types";
import { IconClose, IconCopy } from "../Icons";
import { LoadingDots } from "../LoadingDots";
import styles from "./workspace.module.css";

const ALLOWED_CODE_EXTS = [
  ".html", ".htm", ".css", ".scss", ".js", ".jsx", ".mjs", ".cjs",
  ".ts", ".tsx", ".json", ".py", ".vue", ".svelte", ".md", ".txt",
];

interface BottomInputBarProps {
  auth: AuthCredentials;
  auditId: string | null;
  scanId: string | null;
  selectedControlId: number | null;
  selectedLabel: string | null;
  onOpenAllBrokenFix: () => void;
  onAuthError?: (msg: string) => void;
}

export function BottomInputBar({
  auth,
  auditId,
  scanId,
  selectedControlId,
  selectedLabel,
  onOpenAllBrokenFix,
  onAuthError,
}: BottomInputBarProps) {
  const [open, setOpen] = useState(false);
  const [draft, setDraft] = useState("");
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [images, setImages] = useState<File[]>([]);
  const [codeFiles, setCodeFiles] = useState<File[]>([]);
  const [attachError, setAttachError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const fileRef = useRef<HTMLInputElement | null>(null);

  const handleAttach = (fileList: FileList | null) => {
    if (!fileList) return;
    setAttachError(null);
    const nextImgs = [...images];
    const nextCode = [...codeFiles];

    for (const file of Array.from(fileList)) {
      const lower = file.name.toLowerCase();
      if (file.type === "image/png" || file.type === "image/jpeg" || lower.endsWith(".png") || lower.endsWith(".jpg") || lower.endsWith(".jpeg")) {
        if (nextImgs.length >= 2) {
          setAttachError("At most 2 images can be attached to chat.");
          continue;
        }
        if (file.size > 5 * 1024 * 1024) {
          setAttachError(`${file.name} exceeds 5 MB.`);
          continue;
        }
        nextImgs.push(file);
      } else if (ALLOWED_CODE_EXTS.some((ext) => lower.endsWith(ext))) {
        if (nextCode.length >= 3) {
          setAttachError("At most 3 code files can be attached to chat.");
          continue;
        }
        if (file.size > 100 * 1024) {
          setAttachError(`${file.name} exceeds 100 KB.`);
          continue;
        }
        nextCode.push(file);
      } else {
        setAttachError(`Unsupported attachment type: ${file.name}`);
      }
    }
    setImages(nextImgs);
    setCodeFiles(nextCode);
  };

  const submitMessage = async (
    text: string,
    attachedImgs: File[],
    attachedCode: File[],
    isRetry = false
  ) => {
    const cleaned = text.trim();
    if (!cleaned || busy) return;
    setOpen(true);
    setAttachError(null);

    const history: ChatTurn[] = messages
      .filter((m) => !m.isError)
      .slice(-8)
      .map((m) => ({ role: m.role, text: m.text }));

    if (!isRetry) {
      setMessages((prev) => [
        ...prev,
        { id: `u-${Date.now()}`, role: "user", text: cleaned },
      ]);
      setDraft("");
      setImages([]);
      setCodeFiles([]);
    }

    setBusy(true);
    try {
      const resp = await sendChatMessage({
        message: cleaned,
        history,
        auditId,
        scanId,
        selectedControlId,
        images: attachedImgs,
        codeFiles: attachedCode,
        auth,
      });
      setMessages((prev) => [
        ...prev,
        {
          id: `a-${Date.now()}`,
          role: "assistant",
          text: resp.reply,
          model: resp.model,
        },
      ]);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401 && onAuthError) {
        onAuthError(err.message);
      }
      const msg = err instanceof Error ? err.message : "Chat request failed.";
      const showSample = shouldShowSampleLink(err);
      setMessages((prev) => [
        ...prev,
        {
          id: `e-${Date.now()}`,
          role: "assistant",
          text: showSample ? `${msg} (sample_link)` : msg,
          isError: true,
          retryPayload: { message: cleaned, images: attachedImgs, codeFiles: attachedCode },
        },
      ]);
    } finally {
      setBusy(false);
    }
  };

  const handleCopy = async (id: string, text: string) => {
    try {
      await navigator.clipboard.writeText(text);
    } catch {
      // Clipboard fallback omitted safely.
    }
    setCopiedId(id);
    window.setTimeout(() => setCopiedId(null), 1200);
  };

  return (
    <div className={styles.chatDockWrap}>
      {open && (
        <section className={styles.chatDrawer} aria-label="Gemma 4 diagnostic chat">
          <div className={styles.chatHead}>
            <span>
              Gemma 4 Chat {selectedLabel ? `· Context: ${selectedLabel}` : ""}
            </span>
            <button
              type="button"
              className={`${styles.btn} ${styles.btnSmall}`}
              onClick={() => setOpen(false)}
              aria-label="Collapse chat"
            >
              <IconClose size={12} />
            </button>
          </div>

          <div className={styles.chatThread} role="log" aria-live="polite">
            {messages.length === 0 ? (
              <p className={styles.hint}>
                Ask Gemma 4 about discovered controls, broken verdicts, or attach code/images.
              </p>
            ) : (
              messages.map((m) => (
                <div
                  key={m.id}
                  className={`${styles.chatMsg} ${
                    m.isError
                      ? styles.chatMsgError
                      : m.role === "user"
                        ? styles.chatMsgUser
                        : ""
                  }`}
                >
                  <div className={styles.rowBetween}>
                    <strong style={{ fontSize: 10, textTransform: "uppercase" }}>
                      {m.role === "user" ? "You" : m.isError ? "Error" : m.model ?? "Gemma 4"}
                    </strong>
                    <div className={styles.row}>
                      {!m.isError && m.role === "assistant" && (
                        <button
                          type="button"
                          className={`${styles.btn} ${styles.btnSmall}`}
                          onClick={() => void handleCopy(m.id, m.text)}
                        >
                          <IconCopy size={11} /> {copiedId === m.id ? "Copied" : "Copy"}
                        </button>
                      )}
                      {m.isError && m.retryPayload && (
                        <button
                          type="button"
                          className={`${styles.btn} ${styles.btnSmall} ${styles.btnAmber}`}
                          onClick={() =>
                            void submitMessage(
                              m.retryPayload!.message,
                              m.retryPayload!.images,
                              m.retryPayload!.codeFiles,
                              true
                            )
                          }
                        >
                          Resend
                        </button>
                      )}
                    </div>
                  </div>
                  <span>{m.text.replace(" (sample_link)", "")}</span>
                  {m.isError && m.text.includes("(sample_link)") && (
                    <Link href="/sample" style={{ textDecoration: "underline", fontSize: 11 }}>
                      View offline sample report →
                    </Link>
                  )}
                </div>
              ))
            )}
          </div>
        </section>
      )}

      <div className={styles.chatBar}>
        {(images.length > 0 || codeFiles.length > 0 || attachError) && (
          <div className={styles.chipRow} style={{ width: "100%" }}>
            {images.map((f, i) => (
              <span key={`i-${i}`} className={styles.chip}>
                img: {f.name}
                <button
                  type="button"
                  onClick={() => setImages((p) => p.filter((_, idx) => idx !== i))}
                  style={{ border: "none", background: "transparent", cursor: "pointer" }}
                >
                  ×
                </button>
              </span>
            ))}
            {codeFiles.map((f, i) => (
              <span key={`c-${i}`} className={styles.chip}>
                code: {f.name}
                <button
                  type="button"
                  onClick={() => setCodeFiles((p) => p.filter((_, idx) => idx !== i))}
                  style={{ border: "none", background: "transparent", cursor: "pointer" }}
                >
                  ×
                </button>
              </span>
            ))}
            {attachError && <span className={styles.hint} style={{ color: "var(--error-text)" }}>{attachError}</span>}
          </div>
        )}

        <div className={styles.chatInputRow}>
          <button
            type="button"
            className={`${styles.btn} ${styles.btnSmall}`}
            onClick={() => setOpen((v) => !v)}
          >
            Chat ({messages.length})
          </button>
          <button
            type="button"
            className={`${styles.btn} ${styles.btnSmall}`}
            onClick={onOpenAllBrokenFix}
            disabled={!auditId}
            title="Generate fix plan for all broken controls"
          >
            Fix broken
          </button>
          <input
            ref={fileRef}
            type="file"
            multiple
            accept=".png,.jpg,.jpeg,.html,.htm,.css,.scss,.js,.jsx,.mjs,.cjs,.ts,.tsx,.json,.py,.vue,.svelte,.md,.txt"
            style={{ display: "none" }}
            onChange={(e) => {
              handleAttach(e.target.files);
              e.target.value = "";
            }}
          />
          <button
            type="button"
            className={`${styles.btn} ${styles.btnSmall}`}
            onClick={() => fileRef.current?.click()}
            title="Attach up to 2 images or 3 code files (<= 100 KB)"
          >
            + File
          </button>
          <input
            className={styles.chatInput}
            type="text"
            placeholder="Ask Gemma 4 about this audit..."
            maxLength={2000}
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                void submitMessage(draft, images, codeFiles);
              }
            }}
          />
          <button
            type="button"
            className={`${styles.btn} ${styles.btnSmall} ${styles.btnAmber}`}
            disabled={busy || !draft.trim()}
            onClick={() => void submitMessage(draft, images, codeFiles)}
          >
            {busy ? <LoadingDots /> : "Send"}
          </button>
        </div>
      </div>
    </div>
  );
}
