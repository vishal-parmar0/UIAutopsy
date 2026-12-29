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
import sampleData from "@/lib/sampleReport.json";
import type { Audit, ResultStatus } from "@/lib/types";
import styles from "./sample.module.css";

type FilterKey = "all" | ResultStatus;

const audit = sampleData.audit as Audit;

function buildFixPrompt(): string {
  const broken = audit.results.filter((r) => r.status === "broken");
  const lines = [
    `I audited ${audit.url} with UIAutopsy (saved sample report).`,
    `${audit.totals.works} of ${audit.totals.tested} tested controls passed. Please fix these ${broken.length} broken controls:`,
    "",
  ];
  broken.forEach((r, i) => {
    lines.push(`${i + 1}. #${r.control_id} "${r.control_name || "Control"}" (${r.control_role || "control"})`);
    lines.push(`   - Decided by: ${r.decided_by === "code" ? "Code" : "AI judgement"}`);
    lines.push(`   - Reason: ${r.reason}`);
    if (r.expected_change) lines.push(`   - Expected: ${r.expected_change}`);
  });
  return lines.join("\n");
}

function StatusBadge({ status }: { status: ResultStatus }) {
  if (status === "works") {
    return (
      <span className={`${styles.statusPill} ${styles.pillWorks}`}>
        <IconCheckCircle size={12} />
        Works
      </span>
    );
  }
  if (status === "broken") {
    return (
      <span className={`${styles.statusPill} ${styles.pillBroken}`}>
        <IconCancel size={12} />
        Broken
      </span>
    );
  }
  if (status === "missing") {
    return (
      <span className={`${styles.statusPill} ${styles.pillUnclear}`}>
        <IconVisibilityOff size={12} />
        Not found
      </span>
    );
  }
  return (
    <span className={`${styles.statusPill} ${styles.pillUnclear}`}>
      <IconHelp size={12} />
      Unclear
    </span>
  );
}

export default function SampleReportPage() {
  const [filter, setFilter] = useState<FilterKey>("all");
  const [lightboxSrc, setLightboxSrc] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setLightboxSrc(null);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const filtered = useMemo(() => {
    if (filter === "all") return audit.results;
    return audit.results.filter((r) => r.status === filter);
  }, [filter]);

  const handleCopyPrompt = async () => {
    try {
      await navigator.clipboard.writeText(buildFixPrompt());
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // Ignore clipboard failures in restricted browsers
    }
  };

  return (
    <div className={styles.page}>
      <header className={styles.topBar}>
        <div className={styles.topLeft}>
          <Link href="/" className={styles.brandBtn} aria-label="UIAutopsy home">
            <BrandMark variant="dark" size={22} />
            <span>UIAUTOPSY</span>
          </Link>
          <span className={styles.sampleStamp}>Sample report</span>
        </div>

        <div className={styles.topRight}>
          <ThemeToggle className={styles.btn} />
          <Link href="/" className={styles.btn} aria-label="Back to home">
            <IconHome size={13} />
            <span className={styles.btnLabel}>Home</span>
          </Link>
          <Link href="/audit" className={`${styles.btn} ${styles.btnPrimary}`}>
            <span>Run your own audit ↗</span>
          </Link>
        </div>
      </header>

      <main className={styles.main}>
        <section className={styles.noticeBanner} role="note">
          <div className={styles.noticeLeft}>
            <IconInfo size={16} />
            <span>
              <strong>Sample report</strong> — saved from a real UIAutopsy run against the TaskBoard broken demo (
              <code>/demo/broken</code>) on {sampleData.capturedAt}. This page makes <strong>no API calls</strong> and needs no access code or key.
            </span>
          </div>
          <span className={styles.metaTag}>Offline · Read-only proof</span>
        </section>

        <section className={styles.heroRow}>
          <div className={styles.summaryCard}>
            <div>
              <div className={styles.kicker}>Saved Real Audit · {sampleData.capturedAt}</div>
              <h1 className={styles.title}>
                {audit.totals.works} of {audit.totals.tested} tested controls passed
              </h1>
              <p className={styles.sub}>
                Target: <code>{audit.url}</code>. Four controls were flagged <strong>Broken</strong> by code after producing zero observable change twice; two controls (<strong>About</strong> and <strong>Delete Review design mockup</strong>) were judged <strong>Works</strong> by Gemma 4 using before/after screenshots and measured DOM diffs.
              </p>
            </div>
            <div className={styles.summaryMeta}>
              <span className={styles.metaTag}>{audit.totals.found} found on page</span>
              <span className={styles.metaTag}>{audit.totals.tested} tested</span>
              <span className={styles.metaTag}>{audit.totals.skipped} skipped</span>
              <span className={styles.metaTag}>Click any screenshot to enlarge</span>
            </div>
          </div>

          {sampleData.snapshot && (
            <div className={styles.snapshotCard}>
              <div className={styles.snapshotHead}>
                <span>CAPTURED PAGE SNAPSHOT</span>
                <span style={{ color: "var(--cyan)" }}>{audit.totals.found} controls outlined</span>
              </div>
              <button
                type="button"
                className={styles.snapshotImgBtn}
                onClick={() => setLightboxSrc(sampleData.snapshot)}
                aria-label="Enlarge captured page snapshot"
              >
                <img
                  src={sampleData.snapshot}
                  alt="Captured TaskBoard broken demo screenshot with numbered control outlines"
                  className={styles.snapshotImg}
                />
              </button>
            </div>
          )}
        </section>

        <section className={styles.countsGrid} aria-label="Audit totals">
          <div className={styles.countCard}>
            <span className={styles.countVal}>{audit.totals.found}</span>
            <span className={styles.countLabel}>Found</span>
          </div>
          <div className={styles.countCard}>
            <span className={styles.countVal}>{audit.totals.tested}</span>
            <span className={styles.countLabel}>Tested</span>
          </div>
          <div className={`${styles.countCard} ${styles.countWorks}`}>
            <span className={styles.countVal}>{audit.totals.works}</span>
            <span className={styles.countLabel}>Works</span>
          </div>
          <div className={`${styles.countCard} ${styles.countBroken}`}>
            <span className={styles.countVal}>{audit.totals.broken}</span>
            <span className={styles.countLabel}>Broken</span>
          </div>
          <div className={`${styles.countCard} ${styles.countUnclear}`}>
            <span className={styles.countVal}>{audit.totals.unclear}</span>
            <span className={styles.countLabel}>Unclear</span>
          </div>
          <div className={styles.countCard}>
            <span className={styles.countVal}>{audit.totals.missing}</span>
            <span className={styles.countLabel}>Not found</span>
          </div>
        </section>

        <section className={styles.toolbar}>
          <div className={styles.filterRow} role="group" aria-label="Filter results by status">
            {(
              [
                { key: "all", label: `All (${audit.results.length})` },
                { key: "works", label: `Works (${audit.totals.works})` },
                { key: "broken", label: `Broken (${audit.totals.broken})` },
                { key: "unclear", label: `Unclear (${audit.totals.unclear})` },
                { key: "missing", label: `Not found (${audit.totals.missing})` },
              ] as { key: FilterKey; label: string }[]
            ).map((item) => (
              <button
                key={item.key}
                type="button"
                className={`${styles.filterBtn} ${filter === item.key ? styles.filterBtnActive : ""}`}
                onClick={() => setFilter(item.key)}
              >
                {item.label}
              </button>
            ))}
          </div>

          <button type="button" className={`${styles.btn} ${styles.btnAmber}`} onClick={handleCopyPrompt}>
            <IconCopy size={13} />
            <span>{copied ? "Copied fix prompt!" : "Copy fix prompt"}</span>
          </button>
        </section>

        {filtered.length === 0 ? (
          <div className={styles.emptyState}>
            No controls in this saved sample report have status <strong>{filter}</strong>.
          </div>
        ) : (
          <section className={styles.cardsGrid} aria-label="Sample control results">
            {filtered.map((res) => (
              <article
                key={res.control_id}
                className={`${styles.resultCard} ${
                  res.status === "broken"
                    ? styles.resultBroken
                    : res.status === "works"
                    ? styles.resultWorks
                    : ""
                }`}
              >
                <div className={styles.cardTop}>
                  <span className={styles.cardId}>#{String(res.control_id).padStart(2, "0")}</span>
                  <span className={styles.roleTag}>{res.control_role || "control"}</span>
                </div>

                <h2 className={styles.cardName}>{res.control_name || `Control #${res.control_id}`}</h2>

                <div className={styles.statusRow}>
                  <StatusBadge status={res.status} />
                  <span className={styles.decidedTag}>
                    {res.decided_by === "code" ? "Decided by Code" : "AI judgement"}
                  </span>
                  <span className={styles.decidedTag}>
                    {res.tries} {res.tries === 1 ? "try" : "tries"}
                  </span>
                </div>

                <p className={styles.reason}>{res.reason}</p>

                {(res.before_image || res.after_image) && (
                  <div className={styles.shotsGrid}>
                    {res.before_image && (
                      <figure className={styles.shotFigure}>
                        <figcaption className={styles.shotCap}>BEFORE</figcaption>
                        <img
                          src={res.before_image}
                          alt={`Before screenshot for ${res.control_name || "control"}`}
                          className={styles.shotImg}
                          onClick={() => setLightboxSrc(res.before_image || null)}
                        />
                      </figure>
                    )}
                    {res.after_image && (
                      <figure className={styles.shotFigure}>
                        <figcaption className={styles.shotCap}>AFTER</figcaption>
                        <img
                          src={res.after_image}
                          alt={`After screenshot for ${res.control_name || "control"}`}
                          className={styles.shotImg}
                          onClick={() => setLightboxSrc(res.after_image || null)}
                        />
                      </figure>
                    )}
                  </div>
                )}

                {res.diffs && res.diffs.length > 0 && (
                  <div className={styles.diffsBox}>
                    <strong>Measured DOM changes:</strong>
                    <ul>
                      {res.diffs.map((d, idx) => (
                        <li key={idx}>{d}</li>
                      ))}
                    </ul>
                  </div>
                )}
              </article>
            ))}
          </section>
        )}
      </main>

      {lightboxSrc && (
        <div className={styles.lightbox} onClick={() => setLightboxSrc(null)}>
          <div className={styles.lightboxInner} onClick={(e) => e.stopPropagation()}>
            <img src={lightboxSrc} alt="Enlarged sample screenshot" className={styles.lightboxImg} />
            <div style={{ display: "flex", justifyContent: "flex-end" }}>
              <button type="button" className={styles.btn} onClick={() => setLightboxSrc(null)}>
                <IconClose size={13} />
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
