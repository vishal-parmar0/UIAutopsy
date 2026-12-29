"use client";

import Link from "next/link";
import { useEffect, useRef } from "react";
import {
  IconArrowUp,
  IconClose,
  IconCopy,
  IconHourglass,
  IconPlay,
  IconPlus,
  IconRefresh,
  IconSpark,
} from "@/components/Icons";
import { LoadingDots } from "@/components/LoadingDots";
import type { ChatTurn } from "@/lib/types";
import styles from "./workspace.module.css";

const ACCEPTED_TYPES =
  "image/png,image/jpeg,.js,.jsx,.mjs,.cjs,.ts,.tsx,.css,.scss,.html,.htm,.py,.json,.md,.txt,.vue,.svelte";

interface BottomInputBarProps {
  note: string;
  onNoteChange: (v: string) => void;
  selectedLabel: string | null;
  onClearSelected: () => void;
  attachedImages: File[];
  attachedCode: File[];
  onAddFiles: (files: FileList | null) => void;
  onRemoveImage: (index: number) => void;
  onRemoveCode: (index: number) => void;
  selectedCount: number;
  brokenCount: number;
  busy: boolean;
  panelOpen?: boolean;
  chatMessages: ChatTurn[];
  chatOpen: boolean;
  chatBusy: boolean;
  onToggleChat: () => void;
  onRetryChat: (errorIndex: number) => void;
  onCopyText: (text: string, key: string) => void;
  copiedKey: string | null;
  onFixSelected: () => void;
  onFixAllBroken: () => void;
  hasSavedFixPlan?: boolean;
  onViewFixPlan?: () => void;
  onStartAudit?: () => void;
  startAuditCount?: number;
  startAuditBusy?: boolean;
  onSubmitChat: () => void;
}

export function BottomInputBar({
  note,
  onNoteChange,
  selectedLabel,
  onClearSelected,
  attachedImages,
  attachedCode,
  onAddFiles,
  onRemoveImage,
  onRemoveCode,
  selectedCount,
  brokenCount,
  busy,
  panelOpen,
  chatMessages,
  chatOpen,
  chatBusy,
  onToggleChat,
  onRetryChat,
  onCopyText,
  copiedKey,
  onFixSelected,
  onFixAllBroken,
  hasSavedFixPlan = false,
  onViewFixPlan,
  onStartAudit,
  startAuditCount = 0,
  startAuditBusy = false,
  onSubmitChat,
}: BottomInputBarProps) {
  const fileRef = useRef<HTMLInputElement | null>(null);
  const threadEndRef = useRef<HTMLDivElement | null>(null);
  const isBusy = busy || chatBusy;
  const canSend =
    !isBusy &&
    (note.trim().length > 0 || attachedImages.length > 0 || attachedCode.length > 0);

  useEffect(() => {
    if (chatOpen) {
      threadEndRef.current?.scrollIntoView({ behavior: "smooth" });
    }
  }, [chatMessages, chatOpen, chatBusy]);

  return (
    <div
      data-bottom-dock="true"
      className={`${styles.bottomDock} ${panelOpen ? styles.bottomDockPanelOpen : ""}`}
    >
      <div className={styles.bottomActions}>
        {onStartAudit && (
          <button
            type="button"
            className={`${styles.dockActionBtn} ${startAuditCount > 0 ? styles.dockActionAmber : ""}`}
            disabled={isBusy || startAuditBusy || startAuditCount === 0}
            onClick={onStartAudit}
          >
            <IconPlay size={11} />
            {startAuditBusy ? (
              <>
                Starting
                <LoadingDots />
              </>
            ) : (
              `Start audit (${startAuditCount})`
            )}
          </button>
        )}
        {chatMessages.length > 0 && !chatOpen && (
          <button
            type="button"
            className={styles.dockActionBtn}
            onClick={onToggleChat}
          >
            Chat ({chatMessages.length})
          </button>
        )}
        <button
          type="button"
          className={styles.dockActionBtn}
          disabled={isBusy || selectedCount === 0}
          onClick={onFixSelected}
        >
          <IconSpark size={12} />
          Fix selected ({selectedCount})
        </button>
        <button
          type="button"
          className={`${styles.dockActionBtn} ${brokenCount > 0 ? styles.dockActionAmber : ""}`}
          disabled={isBusy || brokenCount === 0}
          onClick={onFixAllBroken}
        >
          Fix all broken ({brokenCount})
        </button>
        {hasSavedFixPlan && onViewFixPlan && (
          <button
            type="button"
            className={`${styles.dockActionBtn} ${styles.dockActionCyan}`}
            onClick={onViewFixPlan}
          >
            View fix plan
          </button>
        )}
      </div>

      <div className={chatOpen ? styles.chatDockFrame : styles.chatDockClosed}>
        {chatOpen && (
          <section className={styles.chatPanel} aria-label="Gemma 4 chat conversation">
            <div className={styles.chatHead}>
              <span className={styles.chatTitle}>
                <IconSpark size={13} />
                <span>Gemma 4 Chat</span>
                {chatMessages.length > 0 && (
                  <span className={styles.chatCountTag}>{chatMessages.length}</span>
                )}
              </span>
              <div className={styles.chatHeadBtns}>
                <button
                  type="button"
                  className={styles.chatCloseBtn}
                  onClick={onToggleChat}
                  aria-label="Close chat"
                  title="Close chat"
                >
                  <IconClose size={14} />
                </button>
              </div>
            </div>

            <div className={styles.chatScroll}>
              {chatMessages.length === 0 ? (
                <div className={styles.chatEmpty}>
                  Ask Gemma 4 anything about your scan, failing buttons, expected behaviour, or attached code.
                </div>
              ) : (
                chatMessages.map((msg, idx) => (
                  <div
                    key={idx}
                    className={`${styles.chatBubble} ${
                      msg.role === "user"
                        ? styles.chatUser
                        : msg.error
                        ? styles.chatError
                        : styles.chatAssistant
                    }`}
                  >
                    <div className={styles.chatMeta}>
                      <span>
                        {msg.role === "user" ? "You" : msg.model || "Gemma 4"}
                      </span>
                      {msg.role === "assistant" && !msg.error && (
                        <button
                          type="button"
                          className={styles.chatCopyBtn}
                          onClick={() => onCopyText(msg.text, `chat-${idx}`)}
                          title="Copy answer"
                        >
                          <IconCopy size={11} />
                          {copiedKey === `chat-${idx}` ? "Copied" : "Copy"}
                        </button>
                      )}
                    </div>
                    <div className={styles.chatText}>{msg.text}</div>
                    {msg.role === "assistant" && msg.error && (
                      <div className={styles.chatErrorActions}>
                        <button
                          type="button"
                          className={styles.chatRetryBtn}
                          disabled={isBusy}
                          onClick={() => onRetryChat(idx)}
                        >
                          <IconRefresh size={12} />
                          Resend message
                        </button>
                        {msg.showSampleLink && (
                          <Link href="/sample" className={styles.sampleInlineLink}>
                            View sample report →
                          </Link>
                        )}
                      </div>
                    )}
                    {!msg.error && msg.showSampleLink && (
                      <Link href="/sample" className={styles.sampleInlineLink} style={{ marginTop: 4 }}>
                        View sample report →
                      </Link>
                    )}
                  </div>
                ))
              )}
              {chatBusy && (
                <div className={`${styles.chatBubble} ${styles.chatAssistant}`}>
                  <div className={styles.chatThinking}>
                    <IconHourglass size={12} />
                    <span>
                      Gemma 4 is thinking
                      <LoadingDots />
                    </span>
                  </div>
                </div>
              )}
              <div ref={threadEndRef} />
            </div>
          </section>
        )}

        <form
          className={`${styles.promptBar} ${chatOpen ? styles.promptBarConnected : ""}`}
          onSubmit={(e) => {
            e.preventDefault();
            if (canSend) onSubmitChat();
          }}
        >
        {(selectedLabel || attachedImages.length > 0 || attachedCode.length > 0) && (
          <div className={styles.chipRow}>
            {selectedLabel && (
              <span className={`${styles.ctxChip} ${styles.ctxChipAmber}`}>
                in {selectedLabel}
                <button
                  type="button"
                  onClick={onClearSelected}
                  aria-label="Clear selected control context"
                  className={styles.chipClose}
                >
                  <IconClose size={11} />
                </button>
              </span>
            )}
            {attachedImages.map((f, idx) => (
              <span key={`img-${idx}-${f.name}`} className={styles.ctxChip}>
                img: {f.name}
                <button
                  type="button"
                  onClick={() => onRemoveImage(idx)}
                  aria-label={`Remove ${f.name}`}
                  className={styles.chipClose}
                >
                  <IconClose size={11} />
                </button>
              </span>
            ))}
            {attachedCode.map((f, idx) => (
              <span key={`code-${idx}-${f.name}`} className={styles.ctxChip}>
                code: {f.name}
                <button
                  type="button"
                  onClick={() => onRemoveCode(idx)}
                  aria-label={`Remove ${f.name}`}
                  className={styles.chipClose}
                >
                  <IconClose size={11} />
                </button>
              </span>
            ))}
          </div>
        )}

        <div className={styles.promptInputRow}>
          <input
            ref={fileRef}
            type="file"
            multiple
            accept={ACCEPTED_TYPES}
            style={{ display: "none" }}
            onChange={(e) => {
              onAddFiles(e.target.files);
              e.target.value = "";
            }}
          />
          <button
            type="button"
            className={styles.attachBtn}
            onClick={() => fileRef.current?.click()}
            aria-label="Attach image or code file"
            title="Attach PNG/JPEG image or code file"
          >
            <IconPlus size={16} />
          </button>
          <input
            type="text"
            className={styles.promptInput}
            value={note}
            maxLength={2000}
            onChange={(e) => onNoteChange(e.target.value)}
            placeholder="Chat with Gemma 4 about your UI..."
            aria-label="Chat with Gemma 4"
          />
          <button
            type="submit"
            className={styles.sendBtn}
            disabled={!canSend}
            aria-label="Send chat to Gemma 4"
            title="Send message to Gemma 4"
          >
            {isBusy ? <IconHourglass size={15} /> : <IconArrowUp size={15} />}
          </button>
        </div>
      </form>
      </div>
    </div>
  );
}
