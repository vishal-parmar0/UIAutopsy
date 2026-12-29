import Link from "next/link";
import {
  BrandMark,
  CoralCluster,
  FaqClusterBL,
  IconCancel,
  IconCheckCircle,
  IconClock,
  IconFactCheck,
  IconHelp,
  IconInfo,
  IconShield,
  IconSpark,
  IconVisibilityOff,
  PixelBracket,
  PixelClusterBottomLeft,
  PixelClusterTopRight,
  Question3D,
  Shield3D,
} from "@/components/Icons";
import { LandingMotion } from "@/components/LandingMotion";
import { ThemeToggle } from "@/components/ThemeToggle";
import styles from "./landing.module.css";

const TICKER_ITEMS = [
  "BEFORE / AFTER PROOF",
  "NO DATABASE · 1HR AUTO-WIPE",
  "ONE-CLICK FIX PROMPTS",
  "HONEST N OF M COUNTS",
  "REAL CHROMIUM CLICKS",
  "GEMMA 4 VISION",
];

const HERO_TAGS_ROW_1 = [
  "Live URL + Screenshot",
  "Real Chromium clicks",
  "DOM + Network proof",
  "4 stamped verdicts",
];

const HERO_TAGS_ROW_2 = [
  "Catches dead buttons",
  "Flags silent no-ops",
  "Exports fix prompts",
];

const STEPS = [
  {
    title: "Show the screen",
    text: "Paste your app URL and design reference PNG/JPEG, then choose an access code or your own Gemma key. UIAutopsy scans the live DOM and outlines every clickable control.",
    banner: "/art/banner-coral.jpg",
    alt: "Pixel mosaic showing code monitor, bug magnifying glass, and gear",
    tone: "stepCoral" as const,
  },
  {
    title: "Click every control",
    text: "Gemma 4 plans expected behaviour and safe setup steps. A fresh browser context clicks each ticked control, tracking text, styles, storage, dialogs, and errors.",
    banner: "/art/banner-amber.jpg",
    alt: "Pixel mosaic showing browser layout, ruler and pencil, and mobile wireframe",
    tone: "stepAmber" as const,
  },
  {
    title: "Prove the verdict",
    text: "Dead controls are caught twice by code. Changed screens go to Gemma 4 with before-and-after screenshot proof, plus a one-click fix prompt export.",
    banner: "/art/banner-cyan.jpg",
    alt: "Pixel mosaic showing megaphone, bar chart clipboard, and analytics magnifier",
    tone: "stepCyan" as const,
  },
];

const VERDICTS = [
  {
    label: "Works",
    title: "Verified response",
    body: "Clicking produced a real DOM update, style change, or transition matching expected behaviour.",
    stampClass: "stampWorks" as const,
    icon: <IconCheckCircle size={20} />,
    stampIcon: <IconCheckCircle size={12} />,
  },
  {
    label: "Broken",
    title: "Dead or mismatched",
    body: "Zero observable change twice (code check) or confirmed mismatch against expectation (AI judgement).",
    stampClass: "stampBroken" as const,
    icon: <IconCancel size={20} />,
    stampIcon: <IconCancel size={12} />,
  },
  {
    label: "Unclear",
    title: "Needs human eye",
    body: "External link, blocked request, timeout, AI disagreement, or Gemma unavailable for a changed screen.",
    stampClass: "stampUnclear" as const,
    icon: <IconHelp size={20} />,
    stampIcon: <IconHelp size={12} />,
  },
  {
    label: "Not found",
    title: "Missing in live DOM",
    body: "Control appeared in your uploaded design image but could not be found on the live page.",
    stampClass: "stampNotFound" as const,
    icon: <IconVisibilityOff size={20} />,
    stampIcon: <IconVisibilityOff size={12} />,
  },
];

const FAQS = [
  {
    num: "01",
    eyebrow: "AI ENGINE",
    title: "Where is Gemma 4 used?",
    body: (
      <>
        Only in two places: predicting expected changes, setup steps, risky
        flags, and missing controls during Scan; and judging before/after
        screenshots + DOM diffs during Audit. Restricted to{" "}
        <code>gemma-4-26b-a4b-it</code> and <code>gemma-4-31b-it</code>.
      </>
    ),
    foot: "2 GEMMA 4 MODELS ONLY",
    topTone: "faqTopViolet" as const,
    dotTone: "dotViolet" as const,
    icon: <IconSpark size={18} />,
  },
  {
    num: "02",
    eyebrow: "HARDENING",
    title: "How is it secured publicly?",
    body: (
      <>
        DNS resolution blocks private, loopback, link-local, and cloud metadata
        IPs unless <code>ALLOW_LOCAL=true</code> locally. Redirects are
        intercepted, service workers are blocked, and requests require an access
        code (rate-limited) or your own Gemma key.
      </>
    ),
    foot: "DNS + REDIRECT SSRF GUARD",
    topTone: "faqTopCyan" as const,
    dotTone: "dotCyan" as const,
    icon: <IconShield size={18} />,
  },
  {
    num: "03",
    eyebrow: "REPORTING",
    title: "Why never say “everything works”?",
    body: (
      <>
        Reports always state{" "}
        <strong>“N of M tested controls passed”</strong> with exact Works,
        Broken, Unclear, Not found, and Skipped totals so uncertainty is never
        hidden.
      </>
    ),
    foot: "HONEST COUNTS · ZERO FLUFF",
    topTone: "faqTopAmber" as const,
    dotTone: "dotAmber" as const,
    icon: <IconFactCheck size={18} />,
  },
  {
    num: "04",
    eyebrow: "PRIVACY",
    title: "How long are runs stored?",
    body: (
      <>
        Run state lives in memory and screenshots sit on temporary disk — both
        are deleted automatically after 1 hour. No database, no accounts. Do not
        upload real personal data.
      </>
    ),
    foot: "AUTO-WIPED AFTER 60 MIN",
    topTone: "faqTopCoral" as const,
    dotTone: "dotCoral" as const,
    icon: <IconClock size={18} />,
  },
];

const STACK_PILLS = [
  { label: "Next.js 16", dot: "dotCoral" as const },
  { label: "TypeScript", dot: "dotCyan" as const },
  { label: "FastAPI", dot: "dotAmber" as const },
  { label: "Playwright Chromium", dot: "dotCyan" as const },
  { label: "google-genai · Gemma 4", dot: "dotViolet" as const },
  { label: "Pydantic", dot: "dotAmber" as const },
  { label: "Docker", dot: "dotCoral" as const },
];

export default function LandingPage() {
  return (
    <div className={styles.page}>
      <LandingMotion />

      {/* Section 1 — Full-Viewport Coral Hero */}
      <div className={styles.heroOuter}>
        <section className={styles.heroBlock} aria-label="UIAutopsy Hero">
          <div className={styles.heroHalftoneBg} aria-hidden="true" />
          <div className={styles.heroCorners} aria-hidden="true">
            <span className={styles.cornerTL} />
            <span className={styles.cornerTR} />
            <span className={styles.cornerBL} />
            <span className={styles.cornerBR} />
          </div>

          <header className={styles.navbar}>
            <Link href="/" className={styles.wordmark}>
              <span className={styles.wordmarkLogoBox}>
                <BrandMark size={24} />
              </span>
              <span className={styles.wordmarkStack}>
                <span className={styles.wordmarkTopRow}>
                  <span className={styles.wordmarkBig}>UI</span>
                  <span className={styles.wordmarkTiny}>X GEMMA 4 LAB</span>
                </span>
                <span className={styles.wordmarkBig}>AUTOPSY</span>
              </span>
            </Link>

            <nav className={styles.navLinks} aria-label="Primary sections">
              <a href="#how-it-works">How it works</a>
              <a href="#verdicts">Verdicts</a>
              <a href="#faq">FAQ</a>
              <a href="#stack">Tech stack</a>
            </nav>

            <div className={styles.navActions}>
              <Link href="/sample" className={styles.navSampleLink}>
                View sample report
              </Link>
              <ThemeToggle className={styles.navThemeBtn} compact />
              <Link href="/audit" prefetch={false} className={styles.navCta}>
                Start audit ↗
              </Link>
            </div>
          </header>

          <img
            src="/art/starburst-3d.png"
            alt=""
            className={styles.heroStarburst3d}
            aria-hidden="true"
          />
          <PixelClusterTopRight className={styles.heroPixelTR} />
          <PixelClusterBottomLeft className={styles.heroPixelBL} />
          <PixelBracket className={styles.heroBracketBL} />

          <div className={styles.heroCenter}>
            <h1 className={styles.heroTitle}>UI AUTOPSY</h1>
            <div className={styles.heroSubRow}>
              <p className={styles.heroSubline}>X LIVE BUTTON DIAGNOSTICS</p>
            </div>
          </div>

          <div className={styles.heroTagsWrap}>
            <div className={styles.heroTagRow}>
              {HERO_TAGS_ROW_1.map((label) => (
                <span key={label} className={styles.tagPill}>
                  {label}
                </span>
              ))}
            </div>
            <div className={styles.heroTagRow}>
              {HERO_TAGS_ROW_2.map((label) => (
                <span key={label} className={styles.tagPill}>
                  {label}
                </span>
              ))}
            </div>
          </div>

          <img
            src="/art/bolt-3d.png"
            alt=""
            className={styles.heroBolt3d}
            aria-hidden="true"
          />
        </section>
      </div>

      {/* Animated Marquee Ticker */}
      <div className={styles.tickerWrap} aria-hidden="true">
        <div className={styles.tickerTrack}>
          {[...TICKER_ITEMS, ...TICKER_ITEMS].map((item, idx) => (
            <span key={`${item}-${idx}`} className={styles.tickerItem}>
              ◆ {item}
            </span>
          ))}
        </div>
      </div>

      {/* Section 2 — How It Works */}
      <section id="how-it-works" className={styles.section}>
        <div className={styles.panel} data-reveal="">
          <img
            src="/art/eye-3d.png"
            alt=""
            className={styles.eye3d}
            aria-hidden="true"
          />
          <img
            src="/art/brain-3d.png"
            alt=""
            className={styles.brain3d}
            aria-hidden="true"
          />

          <header className={styles.sectionHeader}>
            <h2 className={styles.sectionTitle}>How it works</h2>
            <p className={styles.sectionDesc}>
              AI coding tools copy designs fast — yet leave dead or wrong
              buttons hidden inside. UIAutopsy opens your live app in real
              headless Chromium, clicks every control, and proves what actually
              responded.
            </p>
          </header>

          <div className={styles.stepsGrid}>
            {STEPS.map((step, idx) => (
              <article
                key={step.title}
                className={`${styles.stepCard} ${styles[step.tone]}`}
                data-reveal=""
                data-reveal-delay={String(idx + 1)}
              >
                <div className={styles.bannerFrame}>
                  <img
                    src={step.banner}
                    alt={step.alt}
                    className={styles.bannerImg}
                  />
                </div>
                <h3 className={styles.stepTitle}>{step.title}</h3>
                <p className={styles.stepText}>{step.text}</p>
              </article>
            ))}
          </div>

          <div className={styles.tipBar}>
            <span className={styles.tipLabel}>
              <IconInfo size={14} />
              TIP
            </span>
            <p className={styles.tipText}>
              Testing a laptop-only app? Deploy it publicly, expose it with{" "}
              <code>cloudflared tunnel --url http://localhost:3000</code> , or
              run UIAutopsy locally with <code>ALLOW_LOCAL=true</code> .
            </p>
          </div>
        </div>
      </section>

      {/* Section 3 — Core Verdicts */}
      <section id="verdicts" className={styles.section}>
        <div className={styles.panel} data-reveal="">
          <CoralCluster className={styles.coralClusterTL} />
          <img
            src="/art/arrow-3d.png"
            alt=""
            className={styles.arrow3d}
            aria-hidden="true"
          />
          <img
            src="/art/star-3d.png"
            alt=""
            className={styles.star3d}
            aria-hidden="true"
          />

          <header className={styles.sectionHeader}>
            <h2 className={styles.sectionTitle}>The core verdicts</h2>
            <p className={styles.sectionDesc}>
              Every tested control gets a stamped status paired with an icon,
              text label, and captured browser evidence — never color alone and
              never claiming “everything works”.
            </p>
          </header>

          <div className={styles.violetBlock}>
            <div className={styles.verdictsGrid}>
              {VERDICTS.map((verdict, idx) => (
                <article
                  key={verdict.label}
                  className={styles.verdictCard}
                  data-reveal=""
                  data-reveal-delay={String(idx + 1)}
                >
                  <div className={styles.verdictIconBig}>{verdict.icon}</div>
                  <span
                    className={`${styles.verdictStamp} ${styles[verdict.stampClass]}`}
                  >
                    {verdict.stampIcon}
                    {verdict.label}
                  </span>
                  <h3 className={styles.verdictTitle}>{verdict.title}</h3>
                  <p className={styles.verdictBody}>{verdict.body}</p>
                </article>
              ))}
            </div>
          </div>
        </div>
      </section>

      {/* Section 4 — FAQ & Guarantees + Tech Stack */}
      <section id="faq" className={styles.section}>
        <div className={styles.panel} data-reveal="">
          <Question3D className={styles.question3d} />
          <Shield3D className={styles.shield3d} />
          <FaqClusterBL className={styles.faqClusterBL} />
          <img
            src="/art/brain-3d.png"
            alt=""
            className={styles.faqBrainBR}
            aria-hidden="true"
          />

          <header className={styles.sectionHeader}>
            <h2 className={styles.sectionTitle}>FAQ &amp; guarantees</h2>
            <p className={styles.sectionDesc}>
              Built honestly as a hackathon diagnostic rig — no database, no
              hidden model fallbacks, no invented claims.
            </p>
          </header>

          <div className={styles.faqGrid}>
            {FAQS.map((faq, idx) => (
              <article
                key={faq.num}
                className={styles.faqCard}
                data-reveal=""
                data-reveal-delay={String(idx + 1)}
              >
                <div className={`${styles.faqTop} ${styles[faq.topTone]}`}>
                  <div className={styles.faqTitleWrap}>
                    <span className={styles.faqIconBox}>{faq.icon}</span>
                    <div className={styles.faqTitleStack}>
                      <span className={styles.faqEyebrow}>{faq.eyebrow}</span>
                      <h3 className={styles.faqTitle}>{faq.title}</h3>
                    </div>
                  </div>
                  <span className={styles.faqNumStamp}>{faq.num}</span>
                </div>
                <p className={styles.faqBody}>{faq.body}</p>
                <div className={styles.faqFoot}>
                  <span>{faq.foot}</span>
                  <span className={`${styles.faqDot} ${styles[faq.dotTone]}`} />
                </div>
              </article>
            ))}
          </div>

          <div id="stack" className={styles.stackRack}>
            <span className={styles.stackLabel}>STACK // RIG</span>
            <div className={styles.stackPills}>
              {STACK_PILLS.map((pill) => (
                <span key={pill.label} className={styles.stackPill}>
                  <span className={`${styles.stackBullet} ${styles[pill.dot]}`} />
                  {pill.label}
                </span>
              ))}
            </div>
          </div>
        </div>
      </section>

      {/* Footer CTA */}
      <footer className={styles.footerWrap}>
        <div className={styles.ctaBar} data-reveal="">
          <div className={styles.ctaCopy}>
            <h2 className={styles.ctaTitle}>Ready to autopsy your app?</h2>
            <p className={styles.ctaSub}>
              Launch the 4-step scanner, review detected controls, and export
              proof.
            </p>
          </div>
          <div className={styles.ctaActions}>
            <Link href="/sample" className={styles.btnSampleSecondary}>
              View sample report
            </Link>
            <Link
              href="/audit"
              prefetch={false}
              className={styles.btnCoralPrimary}
            >
              Start audit ↗
            </Link>
          </div>
        </div>

        <div className={styles.footerMeta}>
          <span>UIAutopsy · 3D Halftone Diagnostic Edition</span>
          <span>Show · Click · Prove</span>
        </div>
      </footer>
    </div>
  );
}
