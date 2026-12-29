"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import {
  BrandMark,
  IconCancel,
  IconCheckCircle,
  IconClose,
  IconCopy,
  IconHelp,
  IconHome,
  IconInfo,
  IconVisibilityOff,
} from "@/components/Icons";
import { ThemeToggle } from "@/components/ThemeToggle";
import rawReport from "@/lib/sampleReport.json";
import styles from "./sample.module.css";

type VerdictStatus = "works" | "broken" | "unclear" | "missing";
type FilterKey = "all" | VerdictStatus;

interface SampleResult {
  controlId: number;
  name: string;
  role: string;
  status: VerdictStatus;
  decidedBy: "ai" | "code";
  tries: number;
  reason: string;
  beforeImage: string;
  afterImage: string;
  diffs: string[];
}

interface SampleReport {
  capturedAt: string;
  auditId: string;
  appTitle: string;
  targetUrl: string;
  sourceNote: string;
  snapshotImage: string;
  totals: {
    found: number;
    tested: number;
    works: number;
    broken: number;
    unclear: number;
    missing: number;
  };
  results: SampleResult[];
}

const report = rawReport as SampleReport;

function StatusBadge({ status }: { status: VerdictStatus }) {
  if (status === "works") {
    return (
      <span className={`${styles.statusBadge} ${styles.badgeWorks}`}>
        <IconCheckCircle size={13} />
        Works
      </span>
    );
  }
  if (status === "broken") {
    return (
      <span className={`${styles.statusBadge} ${styles.badgeBroken}`}>
        <IconCancel size={13} />
        Broken
      </span>
    );
  }
  if (status === "unclear") {
    return (
      <span className={`${styles.statusBadge} ${styles.badgeUnclear}`}>
        <IconHelp size={13} />
        Unclear
      </span>
    );
  }
  return (
    <span className={`${styles.statusBadge} ${styles.badgeMissing}`}>
      <IconVisibilityOff size={13} />
      Not found
    </span>
  );
}

function buildFixPrompt(data: SampleReport): string {
  const broken = data.results.filter((r) => r.status === "broken");
  const lines = [
    `Fix the ${broken.length} broken controls found in ${data.appTitle}:`,
    `Summary: ${data.totals.works} of ${data.totals.tested} tested controls passed (${data.totals.found} found).`,
    "",
  ];
  broken.forEach((item) => {
    lines.push(`- #${String(item.controlId).padStart(2, "0")} ${item.name} (${item.role}): ${item.reason}`);
  });
  lines.push("");
  lines.push("Verify each control updates DOM/state cleanly after interaction without introducing runtime errors.");
  return lines.join("\n");
}

export default function SampleReportPage() {
  const [filter, setFilter] = useState<FilterKey>("all");
  const [copied, setCopied] = useState(false);
  const [lightbox, setLightbox] = useState<{ src: string; alt: string } | null>(null);

  useEffect(() => {
    if (!lightbox) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setLightbox(null);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [lightbox]);

  const filteredResults = useMemo(() => {
    if (filter === "all") return report.results;
    return report.results.filter((item) => item.status === filter);
  }, [filter]);

  const filterCounts = useMemo(
    () => ({
      all: report.results.length,
      works: report.totals.works,
      broken: report.totals.broken,
      unclear: report.totals.unclear,
      missing: report.totals.missing,
    }),
    []
  );

  const handleCopyPrompt = async () => {
    const promptText = buildFixPrompt(report);
    try {
      await navigator.clipboard.writeText(promptText);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1800);
    } catch {
      const textarea = document.createElement("textarea");
      textarea.value = promptText;
      document.body.appendChild(textarea);
      textarea.select();
      document.execCommand("copy");
      document.body.removeChild(textarea);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1800);
    }
  };

  return (
    <div className={styles.page}>
      <header className={styles.topBar}>
        <div className={styles.brandGroup}>
          <Link href="/" className={styles.brandLink}>
            <BrandMark size={22} />
            <span>UIAUTOPSY</span>
          </Link>
          <span className={styles.sampleStamp}>Sample report</span>
        </div>

        <div className={styles.topActions}>
          <ThemeToggle className={styles.btn} compact />
          <Link href="/" className={styles.btn} aria-label="Home">
            <IconHome size={14} />
            <span className={styles.btnLabel}>Home</span>
          </Link>
          <Link href="/audit" prefetch={false} className={`${styles.btn} ${styles.btnAmber}`}>
            <span className={styles.runLabelFull}>Run your own audit ↗</span>
            <span className={styles.runLabelShort}>Audit ↗</span>
          </Link>
        </div>
      </header>

      <main className={styles.main}>
        <div className={styles.noticeBanner} role="status">
          <span className={styles.noticeIcon}>
            <IconInfo size={16} />
          </span>
          <p>{report.sourceNote}</p>
        </div>

        <section className={styles.heroRow}>
          <div className={styles.summaryCard}>
            <div>
              <p className={styles.eyebrow}>OFFLINE AUDIT SNAPSHOT</p>
              <h1 className={styles.headline}>
                {report.totals.works} of {report.totals.tested} tested controls passed
              </h1>
            </div>
            <p className={styles.targetLine}>Target: {report.targetUrl}</p>
            <div className={styles.metaRow}>
              <span className={styles.metaChip}>Captured {report.capturedAt}</span>
              <span className={styles.metaChip}>Run {report.auditId.slice(0, 8)}</span>
              <span className={styles.metaChip}>0 API calls</span>
            </div>
          </div>

          <div className={styles.snapshotCard}>
            <div className={styles.snapshotBar}>
              Captured page snapshot ({report.totals.found} controls outlined)
            </div>
            <div className={styles.snapshotWell}>
              <button
                type="button"
                className={styles.shotButton}
                onClick={() =>
                  setLightbox({
                    src: report.snapshotImage,
                    alt: "Captured TaskBoard snapshot with 16 numbered interactive control outlines",
                  })
                }
                aria-label="Enlarge captured page snapshot"
              >
                <img
                  src={report.snapshotImage}
                  alt="Captured TaskBoard snapshot with 16 numbered interactive control outlines"
                  className={styles.snapshotImg}
                />
              </button>
            </div>
          </div>
        </section>

        <section className={styles.countsGrid} aria-label="Audit verdict counts">
          <div className={styles.countCard}>
            <span className={styles.countValue}>{report.totals.found}</span>
            <span className={styles.countLabel}>Found</span>
          </div>
          <div className={styles.countCard}>
            <span className={styles.countValue}>{report.totals.tested}</span>
            <span className={styles.countLabel}>Tested</span>
          </div>
          <div className={`${styles.countCard} ${styles.countWorks}`}>
            <span className={styles.countValue}>{report.totals.works}</span>
            <span className={styles.countLabel}>Works</span>
          </div>
          <div className={`${styles.countCard} ${styles.countBroken}`}>
            <span className={styles.countValue}>{report.totals.broken}</span>
            <span className={styles.countLabel}>Broken</span>
          </div>
          <div className={`${styles.countCard} ${styles.countUnclear}`}>
            <span className={styles.countValue}>{report.totals.unclear}</span>
            <span className={styles.countLabel}>Unclear</span>
          </div>
          <div className={styles.countCard}>
            <span className={styles.countValue}>{report.totals.missing}</span>
            <span className={styles.countLabel}>Not found</span>
          </div>
        </section>

        <div className={styles.toolbar}>
          <div className={styles.filters} role="group" aria-label="Filter results by status">
            {(
              [
                ["all", "All"],
                ["works", "Works"],
                ["broken", "Broken"],
                ["unclear", "Unclear"],
                ["missing", "Not found"],
              ] as const
            ).map(([key, label]) => (
              <button
                key={key}
                type="button"
                className={`${styles.filterPill} ${
                  filter === key ? styles.filterPillActive : ""
                }`}
                onClick={() => setFilter(key)}
                aria-pressed={filter === key}
              >
                {label} ({filterCounts[key]})
              </button>
            ))}
          </div>

          <button
            type="button"
            className={`${styles.btn} ${styles.btnAmber}`}
            onClick={handleCopyPrompt}
          >
            <IconCopy size={14} />
            {copied ? "Copied!" : "Copy fix prompt"}
          </button>
        </div>

        {filteredResults.length === 0 ? (
          <div className={styles.emptyState}>
            No controls with status <strong>{filter === "missing" ? "Not found" : filter}</strong> in this sample snapshot.
          </div>
        ) : (
          <section className={styles.cardsGrid} aria-label="Control verdicts">
            {filteredResults.map((item) => {
              const idLabel = `#${String(item.controlId).padStart(2, "0")}`;
              return (
                <article
                  key={item.controlId}
                  className={`${styles.resultCard} ${
                    item.status === "works" ? styles.cardWorks : styles.cardBroken
                  }`}
                >
                  <div className={styles.cardHeader}>
                    <div className={styles.cardTitleGroup}>
                      <h2 className={styles.cardName}>
                        <span className={styles.cardId}>{idLabel}</span>
                        {item.name}
                      </h2>
                      <div className={styles.cardTags}>
                        <span className={styles.roleTag}>{item.role}</span>
                        <span
                          className={`${styles.decidedTag} ${
                            item.decidedBy === "ai" ? styles.decidedAi : ""
                          }`}
                        >
                          Decided by {item.decidedBy === "ai" ? "AI" : "Code"}
                        </span>
                        <span className={styles.roleTag}>
                          {item.tries} {item.tries === 1 ? "try" : "tries"}
                        </span>
                      </div>
                    </div>
                    <StatusBadge status={item.status} />
                  </div>

                  <div className={styles.shotsGrid}>
                    <figure className={styles.shotFigure}>
                      <figcaption className={styles.shotCaption}>Before</figcaption>
                      <button
                        type="button"
                        className={styles.shotButton}
                        onClick={() =>
                          setLightbox({
                            src: item.beforeImage,
                            alt: `${idLabel} ${item.name} — before click`,
                          })
                        }
                        aria-label={`Enlarge before screenshot for ${item.name}`}
                      >
                        <img
                          src={item.beforeImage}
                          alt={`${idLabel} ${item.name} — before click`}
                          className={styles.shotImg}
                          loading="lazy"
                        />
                      </button>
                    </figure>

                    <figure className={styles.shotFigure}>
                      <figcaption className={styles.shotCaption}>After</figcaption>
                      <button
                        type="button"
                        className={styles.shotButton}
                        onClick={() =>
                          setLightbox({
                            src: item.afterImage,
                            alt: `${idLabel} ${item.name} — after click`,
                          })
                        }
                        aria-label={`Enlarge after screenshot for ${item.name}`}
                      >
                        <img
                          src={item.afterImage}
                          alt={`${idLabel} ${item.name} — after click`}
                          className={styles.shotImg}
                          loading="lazy"
                        />
                      </button>
                    </figure>
                  </div>

                  <p className={styles.reason}>{item.reason}</p>

                  {item.diffs.length > 0 && (
                    <ul className={styles.diffList}>
                      {item.diffs.map((diff) => (
                        <li key={diff}>{diff}</li>
                      ))}
                    </ul>
                  )}
                </article>
              );
            })}
          </section>
        )}
      </main>

      {lightbox && (
        <div
          className={styles.lightbox}
          role="dialog"
          aria-modal="true"
          aria-label={lightbox.alt}
          onClick={() => setLightbox(null)}
        >
          <div
            className={styles.lightboxInner}
            onClick={(event) => event.stopPropagation()}
          >
            <div className={styles.lightboxHead}>
              <span className={styles.lightboxTitle}>{lightbox.alt}</span>
              <button
                type="button"
                className={styles.lightboxClose}
                onClick={() => setLightbox(null)}
                aria-label="Close screenshot preview"
              >
                <IconClose size={16} />
              </button>
            </div>
            <img
              src={lightbox.src}
              alt={lightbox.alt}
              className={styles.lightboxImg}
            />
          </div>
        </div>
      )}
    </div>
  );
}
