import Link from "next/link";
import {
  BrandMark,
  CoralCluster,
  FaqClusterBL,
  IconCancel,
  IconCheckCircle,
  IconClock,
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
  "REAL CHROMIUM CLICKS",
  "GEMMA 4 VISION + DOM DIFFS",
  "CATCHES DEAD BUTTONS",
  "BEFORE / AFTER PROOF",
  "NO DATABASE · 1HR AUTO-WIPE",
  "ONE-CLICK FIX PROMPTS",
  "HONEST N OF M COUNTS",
];

export default function LandingPage() {
  return (
    <div className={styles.page}>
      <LandingMotion />
      {/* SECTION 1: FULL-VIEWPORT CORAL HERO WITH 3D HALFTONE ART */}
      <section className={styles.heroOuter}>
        <div className={styles.heroBlock}>
          <div className={styles.heroHalftoneBg} aria-hidden="true" />
          <div className={styles.heroCorners} aria-hidden="true" />
          {/* Subtle stepped black pixel accents matching poster edges */}
          <PixelClusterTopRight className={styles.heroPixelTR} />
          <PixelClusterBottomLeft className={styles.heroPixelBL} />
          <PixelBracket className={styles.heroBracketBL} />

          {/* Floating 3D extruded halftone cyan starburst & amber lightning bolt */}
          <img
            src="/art/starburst-3d.png"
            alt=""
            aria-hidden="true"
            decoding="async"
            className={styles.heroStarburst3d}
          />
          <img
            src="/art/bolt-3d.png"
            alt=""
            aria-hidden="true"
            decoding="async"
            className={styles.heroBolt3d}
          />

          {/* Clean single-row navbar matching reference */}
          <header className={styles.navbar}>
            <Link href="/" className={styles.wordmark}>
              <span className={styles.wordmarkLogoBox}>
                <BrandMark variant="dark" size={26} />
              </span>
              <span className={styles.wordmarkStack}>
                <span className={styles.wordmarkTop}>
                  <span className={styles.wordmarkBig}>UI</span>
                  <span className={styles.wordmarkTiny}>X GEMMA 4 LAB</span>
                </span>
                <span className={styles.wordmarkBig}>AUTOPSY</span>
              </span>
            </Link>

            <nav className={styles.navLinks} aria-label="Primary">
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
              <Link href="/audit" className={styles.navCta}>
                Start audit ↗
              </Link>
            </div>
          </header>

          {/* Giant Italic Uppercase Display Wordmark */}
          <div className={styles.heroCenter}>
            <h1 className={styles.heroTitle}>UI AUTOPSY</h1>
            <div className={styles.heroSubRow}>
              <span className={styles.heroSubline}>X LIVE BUTTON DIAGNOSTICS</span>
            </div>
          </div>

          {/* Two Centered Rows of Dark Tag Pills */}
          <div className={styles.heroTagsWrap}>
            <div className={styles.tagRow}>
              <span className={styles.tagPill}>Live URL + Screenshot</span>
              <span className={styles.tagPill}>Real Chromium clicks</span>
              <span className={styles.tagPill}>DOM + Network proof</span>
              <span className={styles.tagPill}>4 stamped verdicts</span>
            </div>
            <div className={styles.tagRow}>
              <span className={styles.tagPill}>Catches dead buttons</span>
              <span className={styles.tagPill}>Flags silent no-ops</span>
              <span className={styles.tagPill}>Exports fix prompts</span>
            </div>
          </div>
        </div>
      </section>

      {/* ANIMATED HALFTONE TICKER MARQUEE */}
      <div className={styles.tickerWrap} aria-label="Key capabilities">
        <div className={styles.tickerTrack}>
          {[...TICKER_ITEMS, ...TICKER_ITEMS].map((item, idx) => (
            <span key={idx} className={styles.tickerItem}>
              <span className={styles.tickerDiamond} aria-hidden="true">◆</span>
              {item}
            </span>
          ))}
        </div>
      </div>

      {/* SECTION 2: HOW IT WORKS (3D EYE + BRAIN + 3 MOSAIC BANNERS) */}
      <section id="how-it-works" className={styles.section}>
        <img
          src="/art/eye-3d.png"
          alt=""
          aria-hidden="true"
          decoding="async"
          loading="lazy"
          className={styles.eye3d}
        />
        <img
          src="/art/brain-3d.png"
          alt=""
          aria-hidden="true"
          decoding="async"
          loading="lazy"
          className={styles.brain3d}
        />
        <CoralCluster className={styles.coralClusterBL} />

        <div className={styles.panel} data-reveal>
          <header className={styles.sectionHeader}>
            <h2 className={styles.sectionTitle}>HOW IT WORKS</h2>
            <p className={styles.sectionDesc}>
              AI coding tools copy designs fast — yet leave dead or wrong buttons hidden inside.
              UIAutopsy opens your live app in real headless Chromium, clicks every control, and
              proves what actually responded.
            </p>
          </header>

          <div className={styles.stepsGrid}>
            <article className={`${styles.stepCard} ${styles.stepCoral}`} data-reveal style={{ transitionDelay: "40ms" }}>
              <div className={styles.bannerFrame}>
                <img
                  src="/art/banner-coral.jpg"
                  alt="Code, bug magnifying glass, and settings pixel mosaic"
                  className={styles.bannerImg}
                />
              </div>
              <h3 className={styles.stepCardTitle}>Show the screen</h3>
              <p className={styles.stepCardBody}>
                Paste your app URL and design reference PNG/JPEG, then choose an access code or your
                own Gemma key. UIAutopsy scans the live DOM and outlines every clickable control.
              </p>
            </article>

            <article className={`${styles.stepCard} ${styles.stepAmber}`} data-reveal style={{ transitionDelay: "120ms" }}>
              <div className={styles.bannerFrame}>
                <img
                  src="/art/banner-amber.jpg"
                  alt="Browser window, ruler and brush, and mobile pixel mosaic"
                  className={styles.bannerImg}
                />
              </div>
              <h3 className={styles.stepCardTitle}>Click every control</h3>
              <p className={styles.stepCardBody}>
                Gemma 4 plans expected behaviour and safe setup steps. A fresh browser context
                clicks each ticked control, tracking text, styles, storage, dialogs, and errors.
              </p>
            </article>

            <article className={`${styles.stepCard} ${styles.stepCyan}`} data-reveal style={{ transitionDelay: "200ms" }}>
              <div className={styles.bannerFrame}>
                <img
                  src="/art/banner-cyan.jpg"
                  alt="Megaphone, bar chart, and pie chart magnifying glass pixel mosaic"
                  className={styles.bannerImg}
                />
              </div>
              <h3 className={styles.stepCardTitle}>Prove the verdict</h3>
              <p className={styles.stepCardBody}>
                Dead controls are caught twice by code. Changed screens go to Gemma 4 with
                before-and-after screenshot proof, plus a one-click fix prompt export.
              </p>
            </article>
          </div>

          <div className={styles.tipBar}>
            <span className={styles.tipLabel}>
              <IconInfo size={16} />
              TIP
            </span>
            <p className={styles.tipText}>
              Testing a laptop-only app? Deploy it publicly, expose it with{" "}
              <code>cloudflared tunnel --url http://localhost:3000</code>, or run UIAutopsy locally
              with <code>ALLOW_LOCAL=true</code>.
            </p>
          </div>
        </div>
      </section>

      {/* SECTION 3: CORE VERDICTS (VIOLET BLOCK + 3D ARROW + 3D STAR) */}
      <section id="verdicts" className={styles.section}>
        <img
          src="/art/arrow-3d.png"
          alt=""
          aria-hidden="true"
          decoding="async"
          loading="lazy"
          className={styles.arrow3d}
        />
        <img
          src="/art/star-3d.png"
          alt=""
          aria-hidden="true"
          decoding="async"
          loading="lazy"
          className={styles.star3d}
        />

        <div className={styles.panel} data-reveal>
          <header className={styles.sectionHeader}>
            <h2 className={styles.sectionTitle}>THE CORE VERDICTS</h2>
            <p className={styles.sectionDesc}>
              Every tested control gets a stamped status paired with an icon, text label, and
              captured browser evidence — never color alone and never claiming &ldquo;everything
              works&rdquo;.
            </p>
          </header>

          <div className={styles.violetBlock}>
            <div className={styles.verdictsGrid}>
              <article className={styles.verdictCard} data-reveal style={{ transitionDelay: "40ms" }}>
                <span className={styles.verdictIconBig}>
                  <IconCheckCircle size={24} />
                </span>
                <span className={`${styles.verdictBadge} ${styles.badgeWorks}`}>
                  <IconCheckCircle size={13} />
                  Works
                </span>
                <h3 className={styles.verdictTitle}>Verified response</h3>
                <p className={styles.verdictDesc}>
                  Clicking produced a real DOM update, style change, or transition matching expected
                  behaviour.
                </p>
              </article>

              <article className={styles.verdictCard} data-reveal style={{ transitionDelay: "110ms" }}>
                <span className={styles.verdictIconBig}>
                  <IconCancel size={24} />
                </span>
                <span className={`${styles.verdictBadge} ${styles.badgeBroken}`}>
                  <IconCancel size={13} />
                  Broken
                </span>
                <h3 className={styles.verdictTitle}>Dead or mismatched</h3>
                <p className={styles.verdictDesc}>
                  Zero observable change twice (code check) or confirmed mismatch against expectation
                  (AI judgement).
                </p>
              </article>

              <article className={styles.verdictCard} data-reveal style={{ transitionDelay: "180ms" }}>
                <span className={styles.verdictIconBig}>
                  <IconHelp size={24} />
                </span>
                <span className={`${styles.verdictBadge} ${styles.badgeUnclear}`}>
                  <IconHelp size={13} />
                  Unclear
                </span>
                <h3 className={styles.verdictTitle}>Needs human eye</h3>
                <p className={styles.verdictDesc}>
                  External link, blocked request, timeout, AI disagreement, or Gemma unavailable for
                  a changed screen.
                </p>
              </article>

              <article className={styles.verdictCard} data-reveal style={{ transitionDelay: "250ms" }}>
                <span className={styles.verdictIconBig}>
                  <IconVisibilityOff size={24} />
                </span>
                <span className={`${styles.verdictBadge} ${styles.badgeNotFound}`}>
                  <IconVisibilityOff size={13} />
                  Not found
                </span>
                <h3 className={styles.verdictTitle}>Missing in live DOM</h3>
                <p className={styles.verdictDesc}>
                  Control appeared in your uploaded design image but could not be found on the live
                  page.
                </p>
              </article>
            </div>
          </div>
        </div>
      </section>

      {/* SECTION 4: FAQ & GUARANTEES (COLOR-BLOCKED 3D KEYCAPS + 3D HALFTONE ART) */}
      <section id="faq" className={styles.section}>
        <Question3D className={styles.question3d} />
        <Shield3D className={styles.shield3d} />
        <FaqClusterBL className={styles.faqClusterBL} />
        <img
          src="/art/brain-3d.png"
          alt=""
          aria-hidden="true"
          decoding="async"
          loading="lazy"
          className={styles.faqBrainBR}
        />

        <div className={styles.panel} data-reveal>
          <header className={styles.sectionHeader}>
            <h2 className={styles.sectionTitle}>FAQ &amp; GUARANTEES</h2>
            <p className={styles.sectionDesc}>
              Built honestly as a hackathon diagnostic rig — no database, no hidden model fallbacks,
              no invented claims.
            </p>
          </header>

          <div className={styles.faqGrid}>
            <article className={styles.faqCard} data-reveal style={{ transitionDelay: "40ms" }}>
              <div className={`${styles.faqCardTop} ${styles.faqTopViolet}`}>
                <div className={styles.faqCardHeadLeft}>
                  <span className={styles.faqIconBox}>
                    <IconSpark size={19} />
                  </span>
                  <div className={styles.faqTagBlock}>
                    <span className={styles.faqCode}>AI Engine</span>
                    <h3 className={styles.faqCardTitle}>Where is Gemma 4 used?</h3>
                  </div>
                </div>
                <span className={styles.faqNumStamp}>01</span>
              </div>
              <p className={styles.faqCardBody}>
                Only in two places: predicting expected changes, setup steps, risky flags, and
                missing controls during Scan; and judging before/after screenshots + DOM diffs
                during Audit. Restricted to <code>gemma-4-26b-a4b-it</code> and{" "}
                <code>gemma-4-31b-it</code>.
              </p>
              <div className={styles.faqCardFoot}>
                <span>2 Gemma 4 models only</span>
                <span className={styles.faqFootDot} style={{ background: "var(--violet)" }} />
              </div>
            </article>

            <article className={styles.faqCard} data-reveal style={{ transitionDelay: "110ms" }}>
              <div className={`${styles.faqCardTop} ${styles.faqTopCyan}`}>
                <div className={styles.faqCardHeadLeft}>
                  <span className={styles.faqIconBox}>
                    <IconShield size={19} />
                  </span>
                  <div className={styles.faqTagBlock}>
                    <span className={styles.faqCode}>Hardening</span>
                    <h3 className={styles.faqCardTitle}>How is it secured publicly?</h3>
                  </div>
                </div>
                <span className={styles.faqNumStamp}>02</span>
              </div>
              <p className={styles.faqCardBody}>
                DNS resolution blocks private, loopback, link-local, and cloud metadata IPs unless{" "}
                <code>ALLOW_LOCAL=true</code> locally. Redirects are intercepted, service workers
                are blocked, and requests require an access code (rate-limited) or your own Gemma
                key.
              </p>
              <div className={styles.faqCardFoot}>
                <span>DNS + redirect SSRF guard</span>
                <span className={styles.faqFootDot} style={{ background: "var(--cyan)" }} />
              </div>
            </article>

            <article className={styles.faqCard} data-reveal style={{ transitionDelay: "180ms" }}>
              <div className={`${styles.faqCardTop} ${styles.faqTopAmber}`}>
                <div className={styles.faqCardHeadLeft}>
                  <span className={styles.faqIconBox}>
                    <IconCheckCircle size={19} />
                  </span>
                  <div className={styles.faqTagBlock}>
                    <span className={styles.faqCode}>Reporting</span>
                    <h3 className={styles.faqCardTitle}>Why never say &ldquo;everything works&rdquo;?</h3>
                  </div>
                </div>
                <span className={styles.faqNumStamp}>03</span>
              </div>
              <p className={styles.faqCardBody}>
                Reports always state <strong>&ldquo;N of M tested controls passed&rdquo;</strong>{" "}
                with exact Works, Broken, Unclear, Not found, and Skipped totals so uncertainty is
                never hidden.
              </p>
              <div className={styles.faqCardFoot}>
                <span>Honest counts · zero fluff</span>
                <span className={styles.faqFootDot} style={{ background: "var(--amber)" }} />
              </div>
            </article>

            <article className={styles.faqCard} data-reveal style={{ transitionDelay: "250ms" }}>
              <div className={`${styles.faqCardTop} ${styles.faqTopCoral}`}>
                <div className={styles.faqCardHeadLeft}>
                  <span className={styles.faqIconBox}>
                    <IconClock size={19} />
                  </span>
                  <div className={styles.faqTagBlock}>
                    <span className={styles.faqCode}>Privacy</span>
                    <h3 className={styles.faqCardTitle}>How long are runs stored?</h3>
                  </div>
                </div>
                <span className={styles.faqNumStamp}>04</span>
              </div>
              <p className={styles.faqCardBody}>
                Run state lives in memory and screenshots sit on temporary disk — both are deleted
                automatically after 1 hour. No database, no accounts. Do not upload real personal
                data.
              </p>
              <div className={styles.faqCardFoot}>
                <span>Auto-wiped after 60 min</span>
                <span className={styles.faqFootDot} style={{ background: "var(--coral)" }} />
              </div>
            </article>
          </div>

          <div id="stack" className={styles.stackRack}>
            <span className={styles.stackLabel}>STACK // RIG</span>
            <div className={styles.stackRow}>
              <span className={styles.stackPill}>
                <span className={styles.pillDot} style={{ background: "var(--coral)" }} />
                Next.js 16
              </span>
              <span className={styles.stackPill}>
                <span className={styles.pillDot} style={{ background: "var(--cyan)" }} />
                TypeScript
              </span>
              <span className={styles.stackPill}>
                <span className={styles.pillDot} style={{ background: "var(--amber)" }} />
                FastAPI
              </span>
              <span className={styles.stackPill}>
                <span className={styles.pillDot} style={{ background: "var(--cyan)" }} />
                Playwright Chromium
              </span>
              <span className={styles.stackPill}>
                <span className={styles.pillDot} style={{ background: "var(--violet)" }} />
                google-genai · Gemma 4
              </span>
              <span className={styles.stackPill}>
                <span className={styles.pillDot} style={{ background: "var(--amber)" }} />
                Pydantic
              </span>
              <span className={styles.stackPill}>
                <span className={styles.pillDot} style={{ background: "var(--coral)" }} />
                Docker
              </span>
            </div>
          </div>
        </div>
      </section>

      {/* FINAL CTA & FOOTER */}
      <footer className={styles.footerWrap} data-reveal>
        <div className={styles.ctaBar}>
          <div>
            <h2 className={styles.ctaTitle}>READY TO AUTOPSY YOUR APP?</h2>
            <p className={styles.ctaSub}>
              Launch the 4-step scanner, review detected controls, and export proof.
            </p>
          </div>
          <div className={styles.ctaActions}>
            <Link href="/sample" className={styles.btnSampleSecondary}>
              View sample report
            </Link>
            <Link href="/audit" className={styles.btnCoralPrimary}>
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
