import type { Audit } from "./types";

function escapeHtml(value: string): string {
  return value
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

export function buildFixPrompt(audit: Audit, singleControlId?: number): string {
  const targetBroken =
    singleControlId !== undefined
      ? audit.results.filter((r) => r.control_id === singleControlId)
      : audit.results.filter((r) => r.status === "broken");
  const missing = singleControlId !== undefined ? [] : audit.missing || [];

  const lines: string[] = [
    `Fix the broken UI controls found by UIAutopsy on ${audit.url}:`,
    "",
  ];

  if (targetBroken.length === 0 && missing.length === 0) {
    lines.push("No controls were marked Broken in this run.");
    lines.push(
      `Summary: ${audit.totals.works} of ${audit.totals.tested} tested controls passed (${audit.totals.unclear} unclear).`
    );
    return lines.join("\n");
  }

  if (targetBroken.length > 0) {
    lines.push("Broken controls:");
    targetBroken.forEach((r, idx) => {
      lines.push(
        `${idx + 1}. Control #${r.control_id} (${r.control_role || "control"}: "${r.control_name || "Unnamed"}")`,
        `   - Expected: ${r.expected_change || "Produce visible matching behavior"}`,
        `   - Failure: ${r.reason}`,
        `   - Decided by: ${r.decided_by === "code" ? "Code check" : "AI judgement"} (${r.tries} ${r.tries === 1 ? "try" : "tries"})`
      );
    });
    lines.push("");
  }

  if (missing.length > 0) {
    lines.push("Controls visible in the design but missing from the page:");
    missing.forEach((m) => lines.push(`- ${m}`));
    lines.push("");
  }

  lines.push("Please fix each issue without changing the visual design, then tell me how to re-test.");
  return lines.join("\n");
}

export function buildStandaloneHtmlReport(audit: Audit): string {
  const rows = audit.results
    .map((r) => {
      const label =
        r.status === "works"
          ? "✓ Works"
          : r.status === "broken"
          ? "✕ Broken"
          : r.status === "missing"
          ? "◌ Not found"
          : "? Unclear";
      const decided = r.decided_by === "code" ? "Code" : "AI judgement";
      return `
        <article class="card">
          <div class="card-head">
            <div class="card-title-row">
              <span class="badge badge-${escapeHtml(r.status)}">${escapeHtml(label)}</span>
              <strong>#${r.control_id} ${escapeHtml(r.control_name || "Unnamed control")}</strong>
              <span class="badge badge-violet">${escapeHtml(decided)}</span>
            </div>
            <span class="meta">${escapeHtml(r.control_role || "control")} · ${r.tries} ${r.tries === 1 ? "try" : "tries"}</span>
          </div>
          ${r.expected_change ? `<p class="desc"><strong>Expected:</strong> ${escapeHtml(r.expected_change)}</p>` : ""}
          <p class="desc">${escapeHtml(r.reason)}</p>
        </article>`;
    })
    .join("\n");

  const missingSection =
    audit.missing && audit.missing.length > 0
      ? `<section class="panel"><h2>NOT FOUND IN LIVE DOM</h2><ul>${audit.missing
          .map((m) => `<li>${escapeHtml(m)}</li>`)
          .join("")}</ul></section>`
      : "";

  return `<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>UIAutopsy Report</title>
  <style>
    * { box-sizing: border-box; margin: 0; padding: 0; border-radius: 0px; }
    body { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; max-width: 980px; margin: 32px auto; padding: 0 20px 48px; color: #F5F2EB; background: #181818; }
    h1 { font-family: system-ui, sans-serif; font-style: italic; font-weight: 800; font-size: 38px; text-transform: uppercase; letter-spacing: -0.5px; margin-bottom: 6px; }
    .sub { color: #B5B2AA; font-size: 13px; margin-bottom: 24px; }
    .grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 14px; margin-bottom: 24px; }
    .stat { border: 2px solid #101010; border-bottom-width: 6px; padding: 14px; }
    .stat strong { font-family: system-ui, sans-serif; font-style: italic; font-size: 34px; display: block; margin-top: 6px; }
    .s-works { background: #7CB5C8; color: #101010; }
    .s-broken { background: #D45D47; color: #101010; }
    .s-unclear { background: #E9B63B; color: #101010; }
    .s-miss { background: #2E2E2E; color: #F5F2EB; border-color: #3D3D38; }
    .card { background: #222222; border: 2px solid #3D3D38; padding: 18px; margin-bottom: 14px; }
    .card-head { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 10px; margin-bottom: 10px; }
    .card-title-row { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; }
    .badge { font-size: 12px; font-weight: 700; padding: 3px 9px; border: 2px solid #101010; display: inline-block; }
    .badge-works { background: #7CB5C8; color: #101010; }
    .badge-broken { background: #D45D47; color: #101010; }
    .badge-unclear { background: #E9B63B; color: #101010; }
    .badge-missing { background: #2E2E2E; color: #F5F2EB; }
    .badge-violet { background: #5A4AE3; color: #FFFFFF; border-width: 1px; }
    .meta { font-size: 12px; color: #B5B2AA; }
    .desc { font-size: 13px; color: #F5F2EB; line-height: 1.5; margin-top: 6px; }
    .panel { background: #222222; border: 2px solid #3D3D38; padding: 18px; margin-top: 20px; }
    .panel h2 { font-size: 14px; margin-bottom: 10px; }
    .panel ul { padding-left: 20px; font-size: 13px; color: #B5B2AA; }
    @media (max-width: 640px) { .grid { grid-template-columns: repeat(2, 1fr); } }
  </style>
</head>
<body>
  <h1>AUDIT REPORT</h1>
  <p class="sub">${audit.totals.works} of ${audit.totals.tested} tested controls passed · ${audit.totals.skipped} skipped · Target: ${escapeHtml(audit.url)}</p>
  <div class="grid">
    <div class="stat s-works">Works<strong>${audit.totals.works}</strong></div>
    <div class="stat s-broken">Broken<strong>${audit.totals.broken}</strong></div>
    <div class="stat s-unclear">Unclear<strong>${audit.totals.unclear}</strong></div>
    <div class="stat s-miss">Not found<strong>${audit.totals.missing}</strong></div>
  </div>
  ${rows}
  ${missingSection}
</body>
</html>`;
}
