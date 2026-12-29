import type { Audit } from "./types";

function escapeHtml(value: string): string {
  return value
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function uniqueExamples(rawList: string, limit = 3): string[] {
  const seen = new Set<string>();
  const out: string[] = [];
  for (const part of rawList.split(";")) {
    const cleaned = part.trim().replace(/^['"]|['"]$/g, "").trim();
    if (!cleaned || seen.has(cleaned.toLowerCase())) continue;
    seen.add(cleaned.toLowerCase());
    out.push(cleaned);
    if (out.length >= limit) break;
  }
  return out;
}

export function formatHumanDiff(raw: string): string {
  const text = (raw || "").trim();
  if (!text) return "";

  const urlMatch = text.match(/^URL changed from '([^']+)' to '([^']+)'$/i);
  if (urlMatch) {
    return `URL changed from ${urlMatch[1]} to ${urlMatch[2]}`;
  }

  const titleMatch = text.match(/^Page title changed from '([^']*)' to '([^']*)'$/i);
  if (titleMatch) {
    return `Page title changed from "${titleMatch[1]}" to "${titleMatch[2]}"`;
  }

  const removedMatch = text.match(/^Text removed \((\d+) line\(s\)\):\s*(.*)$/i);
  if (removedMatch) {
    const examples = uniqueExamples(removedMatch[2]);
    return examples.length > 0
      ? `Previous view replaced (${removedMatch[1]} lines removed, e.g. ${examples.join(", ")})`
      : `Previous view replaced (${removedMatch[1]} lines removed)`;
  }

  const addedMatch = text.match(/^Text added \((\d+) line\(s\)\):\s*(.*)$/i);
  if (addedMatch) {
    const examples = uniqueExamples(addedMatch[2]);
    return examples.length > 0
      ? `New content shown (${addedMatch[1]} lines added, e.g. ${examples.join(", ")})`
      : `New content shown (${addedMatch[1]} lines added)`;
  }

  const stateMatch = text.match(/^Control state '([^']+)' changed from '([^']+)' to '([^']+)'$/i);
  if (stateMatch) {
    const [, name, before, after] = stateMatch;
    if (before === "pressed=false" && after === "pressed=true") {
      return `"${name}" toggled to active (pressed)`;
    }
    if (before === "pressed=true" && after === "pressed=false") {
      return `"${name}" toggled to inactive (unpressed)`;
    }
    return `"${name}" state changed (${before} → ${after})`;
  }

  const formMatch = text.match(/^Form value '([^']+)' changed from '([^']*)' to '([^']*)'$/i);
  if (formMatch) {
    const [, field, before, after] = formMatch;
    if (!after) return `Input ${field} cleared (was "${before}")`;
    if (!before) return `Input ${field} set to "${after}"`;
    return `Input ${field} changed from "${before}" to "${after}"`;
  }

  return text;
}

export function splitHumanReason(
  rawReason: string,
  status?: Audit["results"][number]["status"],
  hasDiffs?: boolean
): { headline: string; note: string | null } {
  const cleaned = (rawReason || "").trim();
  const noteIdx = cleaned.indexOf("Note:");
  let main = cleaned;
  let note: string | null = null;

  if (noteIdx >= 0) {
    main = cleaned.slice(0, noteIdx).trim().replace(/\.$/, "");
    note = cleaned
      .slice(noteIdx + 5)
      .trim()
      .replace(/\s*Your expectation was not rejected;\s*try\b/i, " Try")
      .replace(/\s*Your expectation was not rejected;\s*/i, " ");
  } else {
    const parensMatch = cleaned.match(/^(.*?)\(([^()]*Gemma 4[^()]*)\)\.\s*(.*)$/i);
    if (parensMatch) {
      main = parensMatch[1].trim();
      note = `${parensMatch[2].trim()}. ${parensMatch[3].trim()}`.trim();
    }
  }

  // Replace raw/truncated diff dumps inside the headline with a clear sentence.
  if (
    /^Page changed\s*[—-]\s*Observed change\s*\(/i.test(main) ||
    /^The page visibly updated after clicking\s*\(/i.test(main)
  ) {
    main =
      status === "unclear"
        ? "This control responded when clicked and changed the page, so its new behaviour needs a quick human or AI review."
        : "This control responded when clicked and visibly updated the page.";
  } else if (status === "unclear" && !main && hasDiffs) {
    main = "This control responded when clicked and changed the page, but the verdict could not be finalized automatically.";
  }

  return { headline: main, note };
}

function formatControlPromptBlock(audit: Audit, r: Audit["results"][number], prefix: string): string[] {
  const ctrl = audit.controls.find((c) => c.id === r.control_id);
  const name = r.control_name || ctrl?.name || "Unnamed";
  const role = r.control_role || ctrl?.role || "control";
  const decided = r.decided_by === "code" ? "Code check" : "Gemma 4 AI judgement";
  const triesLabel = `${r.tries} ${r.tries === 1 ? "try" : "tries"}`;
  const { headline, note } = splitHumanReason(r.reason, r.status, Boolean(r.diffs?.length));

  const statusText =
    r.status === "unclear"
      ? "Unclear (needs review)"
      : r.status === "broken"
      ? "Broken"
      : r.status === "works"
      ? "Works"
      : "Not found";

  const lines: string[] = [
    `${prefix}Control: #${r.control_id} "${name}" (${role})`,
    `Status: ${statusText} — Real control clicked (${triesLabel}, ${decided})`,
    `Expected: ${r.expected_change || "Produce a visible change matching its label."}`,
    `Summary: ${headline}`,
  ];

  if (r.diffs && r.diffs.length > 0) {
    lines.push("What changed after clicking:");
    r.diffs.slice(0, 6).forEach((d) => {
      lines.push(`  • ${formatHumanDiff(d)}`);
    });
  } else {
    lines.push("What changed after clicking: No observable DOM, URL, or state change.");
  }

  if (r.errors && r.errors.length > 0) {
    lines.push("Errors recorded:");
    r.errors.slice(0, 4).forEach((err) => {
      lines.push(`  • ${err}`);
    });
  }

  if (note) {
    lines.push(`AI status note: ${note}`);
  }

  if (ctrl?.locator) {
    lines.push(`Element selector: ${ctrl.locator}`);
  }

  return lines;
}

export function buildFixPrompt(audit: Audit, singleControlId?: number): string {
  if (singleControlId !== undefined) {
    const match = audit.results.find((r) => r.control_id === singleControlId);
    const ctrl = audit.controls.find((c) => c.id === singleControlId);
    if (!match) {
      return [
        `Control: #${singleControlId} "${ctrl?.name || "Unnamed"}" (${ctrl?.role || "control"})`,
        `Page: ${audit.url}`,
        "",
        "This control has not been tested in the current audit run yet. Run Start audit first to capture its real after-click behaviour.",
      ].join("\n");
    }

    const title =
      match.status === "unclear"
        ? `Review requested for "${match.control_name || ctrl?.name || "control"}" on ${audit.url}`
        : match.status === "broken"
        ? `Fix requested for "${match.control_name || ctrl?.name || "control"}" on ${audit.url}`
        : `Verify "${match.control_name || ctrl?.name || "control"}" on ${audit.url}`;

    const task =
      match.status === "unclear"
        ? "Task: Inspect this control's click handler and confirm whether the changes above match the intended UX. If anything is missing, confusing, or broken, fix it and share how to re-test."
        : match.status === "broken"
        ? "Task: Fix this control without changing unrelated visual design, then share how to re-test."
        : "Task: Double-check edge cases (accessibility, error states, repeat clicks) and confirm nothing regressed.";

    return [title, "", ...formatControlPromptBlock(audit, match, ""), "", task].join("\n");
  }

  const targetBroken = audit.results.filter((r) => r.status === "broken");
  const targetUnclear = audit.results.filter((r) => r.status === "unclear");
  const missing = audit.missing || [];

  const lines: string[] = [
    `UIAutopsy Audit Review — ${audit.url}`,
    `Summary: ${audit.totals.works} of ${audit.totals.tested} tested controls passed (${audit.totals.broken} broken, ${audit.totals.unclear} unclear, ${audit.totals.skipped} skipped).`,
    "",
  ];

  if (targetBroken.length === 0 && targetUnclear.length === 0 && missing.length === 0) {
    lines.push("No controls were marked Broken or Unclear in this run.");
    return lines.join("\n");
  }

  if (targetBroken.length > 0) {
    lines.push("BROKEN CONTROLS");
    lines.push("---------------");
    targetBroken.forEach((r, idx) => {
      lines.push(...formatControlPromptBlock(audit, r, `${idx + 1}. `), "");
    });
  }

  if (targetUnclear.length > 0) {
    lines.push("UNCLEAR CONTROLS (real controls clicked — review after-behaviour)");
    lines.push("----------------------------------------------------------------");
    targetUnclear.forEach((r, idx) => {
      lines.push(...formatControlPromptBlock(audit, r, `${idx + 1}. `), "");
    });
  }

  if (missing.length > 0) {
    lines.push("MISSING FROM LIVE PAGE");
    lines.push("----------------------");
    missing.forEach((m) => lines.push(`  • ${m}`));
    lines.push("");
  }

  lines.push("Task: Address each listed control individually without changing unrelated visual design, then share how to re-test.");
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
