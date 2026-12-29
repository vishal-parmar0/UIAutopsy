/**
 * Canonical report export helpers shared by /audit and /sample (Phase 11).
 * HTML export is strictly text-only (no embedded screenshots claimed) and escapes
 * every untrusted value to prevent stored or reflected XSS.
 */

import type { Audit, AuditResult, AuditTotals, Control, MissingItem, ScanResponse } from "./types";

export interface PromptIssueItem {
  controlId: number;
  name: string;
  role: string;
  status: string;
  reason: string;
  evidence?: string[];
  aiExplanation?: string;
  suggestedFix?: string;
  limitations?: string[];
}

export interface JsonReportPayload {
  schemaVersion: "1.0";
  generatedAt: string;
  provenance: "UIAutopsy live audit (Gemma 4 + Playwright Chromium)";
  scan: {
    scanId: string;
    url: string;
    pageTitle: string;
    section: string;
    batchOffset: number;
    totalAvailableControls: number;
    gemmaPlanningAvailable: boolean;
  } | null;
  audit: {
    auditId: string;
    url: string;
    state: string;
    summary: string;
    totals: AuditTotals;
    controls: Control[];
    results: AuditResult[];
    missing: MissingItem[];
  };
}

export function escapeHtml(raw: string): string {
  return String(raw ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

export function sanitizeHrefUrl(raw: string): string {
  const trimmed = (raw || "").trim();
  try {
    const parsed = new URL(trimmed);
    if (parsed.protocol === "http:" || parsed.protocol === "https:") {
      return escapeHtml(parsed.toString());
    }
  } catch {
    // Reject non-URL or dangerous schemes.
  }
  return "";
}

export function buildJsonExport(
  audit: Audit,
  scan: ScanResponse | null,
  generatedAt: string = new Date().toISOString()
): JsonReportPayload {
  return {
    schemaVersion: "1.0",
    generatedAt,
    provenance: "UIAutopsy live audit (Gemma 4 + Playwright Chromium)",
    scan: scan
      ? {
          scanId: scan.scan_id,
          url: scan.url,
          pageTitle: scan.page_title,
          section: scan.section,
          batchOffset: scan.batch_offset,
          totalAvailableControls: scan.total_available_controls,
          gemmaPlanningAvailable: scan.gemma_available,
        }
      : null,
    audit: {
      auditId: audit.id,
      url: audit.url,
      state: audit.state,
      summary: audit.message,
      totals: audit.totals,
      controls: audit.controls,
      results: audit.results,
      missing: audit.missing,
    },
  };
}

export function buildHtmlExport(
  audit: Audit,
  generatedAt: string = new Date().toISOString()
): string {
  const nameById = new Map(audit.controls.map((c) => [c.id, c]));
  const safeUrlHref = sanitizeHrefUrl(audit.url);
  const safeUrlText = escapeHtml(audit.url);
  const urlMarkup = safeUrlHref
    ? `<a href="${safeUrlHref}" rel="noopener noreferrer">${safeUrlText}</a>`
    : safeUrlText;

  const cards = audit.results
    .map((r) => {
      const ctrl = nameById.get(r.control_id);
      const name = escapeHtml(ctrl?.name ?? `Control #${r.control_id}`);
      const role = escapeHtml(ctrl?.role ?? "control");
      const status = escapeHtml(r.deterministic_verdict.status.toUpperCase());
      const badgeClass =
        r.deterministic_verdict.status === "works"
          ? "works"
          : r.deterministic_verdict.status === "broken"
            ? "broken"
            : r.deterministic_verdict.status === "unclear"
              ? "unclear"
              : "not-found";
      const diffsHtml =
        r.diffs.length > 0
          ? `<ul>${r.diffs.map((d) => `<li>${escapeHtml(d)}</li>`).join("")}</ul>`
          : "<p class=\"muted\">No observable DOM/style/URL diffs captured.</p>";
      const errorsHtml =
        r.errors.length > 0
          ? `<div class="warn"><strong>Runtime errors:</strong><ul>${r.errors
              .map((e) => `<li>${escapeHtml(e)}</li>`)
              .join("")}</ul></div>`
          : "";
      const ai = r.ai_assessment;
      const aiHtml =
        ai && ai.status === "completed"
          ? `<div class="sub">
              <h4>Gemma 4 Assessment (${escapeHtml(ai.model ?? "gemma-4")})</h4>
              <p>${escapeHtml(ai.explanation)}</p>
              ${
                ai.agrees_with_deterministic === false
                  ? `<p class="review"><strong>Disagrees with deterministic verdict:</strong> ${escapeHtml(ai.disagreement_reason ?? "")}</p>`
                  : ""
              }
              ${ai.potential_issue ? `<p><strong>Potential issue:</strong> ${escapeHtml(ai.potential_issue)}</p>` : ""}
              ${ai.suggested_fix ? `<p><strong>Suggested fix:</strong> ${escapeHtml(ai.suggested_fix)}</p>` : ""}
              ${ai.uncertainty ? `<p class="muted"><strong>Uncertainty:</strong> ${escapeHtml(ai.uncertainty)}</p>` : ""}
            </div>`
          : ai
            ? `<div class="sub"><h4>Gemma 4 Assessment (${escapeHtml(ai.status)})</h4><p class="muted">${escapeHtml(ai.error_message || ai.explanation || "AI assessment unavailable.")}</p></div>`
            : "";

      const limitsHtml =
        r.deterministic_verdict.limitations.length > 0
          ? `<p class="muted"><strong>Limitations:</strong> ${escapeHtml(r.deterministic_verdict.limitations.join(" "))}</p>`
          : "";

      return `<article class="card">
        <header class="card-head">
          <div><span class="id">#${String(r.control_id).padStart(2, "0")}</span> <strong>${name}</strong> <span class="role">[${role}]</span></div>
          <span class="badge ${badgeClass}">${status}</span>
        </header>
        <div class="sub">
          <h4>Deterministic Verdict (code · ${escapeHtml(r.deterministic_verdict.confidence)})</h4>
          <p>${escapeHtml(r.deterministic_verdict.reason)}</p>
          ${diffsHtml}
          ${errorsHtml}
          ${limitsHtml}
        </div>
        ${aiHtml}
      </article>`;
    })
    .join("\n");

  const missingHtml =
    audit.missing.length > 0
      ? `<section class="panel"><h2>Missing from Live DOM (${audit.missing.length})</h2><ul>${audit.missing
          .map(
            (m) =>
              `<li><strong>${escapeHtml(m.name)}</strong> (${escapeHtml(m.role)}): ${escapeHtml(m.reason)}</li>`
          )
          .join("")}</ul></section>`
      : "";

  return `<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>UIAutopsy Report — ${safeUrlText}</title>
  <style>
    body{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;background:#181818;color:#f5f2eb;margin:0;padding:24px;line-height:1.5;font-size:13px;}
    .wrap{max-width:960px;margin:0 auto;display:grid;gap:16px;}
    .hero,.panel,.card{background:#222;border:2px solid #101010;border-bottom-width:5px;padding:16px;}
    .hero{background:#d45d47;color:#101010;}
    .hero a{color:#101010;font-weight:700;}
    h1,h2,h4{margin:0 0 8px 0;text-transform:uppercase;letter-spacing:.02em;}
    .note{background:#2a210b;color:#e9b63b;border:2px solid #e9b63b;padding:10px 12px;font-size:12px;}
    .totals{display:grid;grid-template-columns:repeat(auto-fit,minmax(100px,1fr));gap:8px;}
    .tbox{background:#181818;border:2px solid #101010;padding:10px;text-align:center;}
    .tbox strong{display:block;font-size:20px;}
    .card-head{display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;margin-bottom:10px;}
    .badge{padding:3px 8px;border:2px solid #101010;font-weight:700;font-size:11px;color:#101010;}
    .works{background:#7cb5c8;}.broken{background:#d45d47;}.unclear{background:#e9b63b;}.not-found{background:#2e2e2e;color:#f5f2eb;}
    .sub{background:#181818;border:1px solid #3d3d38;padding:10px 12px;margin-top:8px;}
    .muted{color:#b5b2aa;font-size:12px;}
    .role,.id{color:#b5b2aa;}
    .warn{color:#f3a698;margin-top:6px;}
    .review{color:#e9b63b;}
    ul{margin:6px 0 0 18px;padding:0;}
  </style>
</head>
<body>
  <main class="wrap">
    <section class="hero">
      <h1>UIAutopsy Diagnostic Report</h1>
      <p><strong>Target:</strong> ${urlMarkup}</p>
      <p><strong>Summary:</strong> ${escapeHtml(audit.message)}</p>
      <p><strong>Generated:</strong> ${escapeHtml(generatedAt)} · <strong>Run ID:</strong> ${escapeHtml(audit.id)}</p>
    </section>
    <div class="note">Text-only standalone export: screenshots are intentionally not embedded in this HTML file. Open the live workspace or JSON metadata for image references.</div>
    <section class="totals">
      <div class="tbox"><strong>${audit.totals.found}</strong>Found</div>
      <div class="tbox"><strong>${audit.totals.tested}</strong>Tested</div>
      <div class="tbox"><strong>${audit.totals.works}</strong>Works</div>
      <div class="tbox"><strong>${audit.totals.broken}</strong>Broken</div>
      <div class="tbox"><strong>${audit.totals.unclear}</strong>Unclear</div>
      <div class="tbox"><strong>${audit.totals.not_found}</strong>Not found</div>
      <div class="tbox"><strong>${audit.totals.skipped}</strong>Skipped</div>
    </section>
    ${missingHtml}
    ${cards || '<div class="panel"><p class="muted">No control results recorded.</p></div>'}
  </main>
</body>
</html>`;
}

export function buildFixPrompt(params: {
  title: string;
  targetUrl?: string;
  summary: string;
  issues: PromptIssueItem[];
}): string {
  const targetLine = params.targetUrl ? `Target: ${params.targetUrl}\n` : "";
  const lines: string[] = [
    `# Fix Request — ${params.title}`,
    "",
    `${targetLine}Summary: ${params.summary}`,
    "",
  ];

  if (params.issues.length === 0) {
    lines.push("No broken controls were included in this fix prompt.");
  } else {
    params.issues.forEach((issue) => {
      lines.push(
        `## #${String(issue.controlId).padStart(2, "0")} ${issue.name} (${issue.role}) — ${issue.status.toUpperCase()}`
      );
      lines.push(`- Deterministic reason: ${issue.reason}`);
      if (issue.evidence && issue.evidence.length > 0) {
        lines.push(`- Evidence: ${issue.evidence.slice(0, 6).join(" | ")}`);
      }
      if (issue.aiExplanation) {
        lines.push(`- Gemma 4 explanation: ${issue.aiExplanation}`);
      }
      if (issue.suggestedFix) {
        lines.push(`- Suggested fix: ${issue.suggestedFix}`);
      }
      if (issue.limitations && issue.limitations.length > 0) {
        lines.push(`- Limitations: ${issue.limitations.join(" ")}`);
      }
      lines.push("");
    });
  }

  lines.push(
    "Verify each fix updates DOM/state cleanly after interaction without introducing console or runtime errors."
  );
  return lines.join("\n");
}

export function buildFixPromptFromAudit(audit: Audit): string {
  const nameById = new Map(audit.controls.map((c) => [c.id, c]));
  const broken = audit.results.filter((r) => r.deterministic_verdict.status === "broken");
  const list = broken.length > 0 ? broken : audit.results;
  return buildFixPrompt({
    title: `${list.length} ${broken.length > 0 ? "broken" : "audited"} control(s)`,
    targetUrl: audit.url,
    summary: `${audit.totals.works} of ${audit.totals.tested} tested controls passed (${audit.totals.found} found).`,
    issues: list.map((r) => {
      const ctrl = nameById.get(r.control_id);
      return {
        controlId: r.control_id,
        name: ctrl?.name ?? `Control #${r.control_id}`,
        role: ctrl?.role ?? "control",
        status: r.deterministic_verdict.status,
        reason: r.deterministic_verdict.reason,
        evidence: r.diffs.length > 0 ? r.diffs : r.deterministic_verdict.evidence,
        aiExplanation:
          r.ai_assessment?.status === "completed" ? r.ai_assessment.explanation : undefined,
        suggestedFix:
          r.ai_assessment?.status === "completed" ? r.ai_assessment.suggested_fix : undefined,
        limitations: r.deterministic_verdict.limitations,
      };
    }),
  });
}

export function triggerFileDownload(filename: string, content: string, mimeType: string): void {
  const blob = new Blob([content], { type: mimeType });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  document.body.removeChild(anchor);
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}
