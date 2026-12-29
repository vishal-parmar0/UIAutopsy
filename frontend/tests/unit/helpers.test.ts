import assert from "node:assert/strict";
import test from "node:test";
import {
  assertSafeTransportForUserKey,
  buildAuthHeaders,
  shouldShowSampleLink,
  ApiError,
} from "../../lib/api";
import {
  buildFixPrompt,
  buildFixPromptFromAudit,
  buildHtmlExport,
  buildJsonExport,
  escapeHtml,
  sanitizeHrefUrl,
} from "../../lib/ReportExport";
import {
  HISTORY_MAX_ENTRIES,
  HISTORY_TTL_MS,
  pruneHistoryEntries,
} from "../../lib/history";
import type { Audit, HistoryEntry } from "../../lib/types";

const sampleAudit: Audit = {
  id: "0123456789abcdef0123456789abcdef",
  url: "https://example.com/app",
  state: "done",
  done: 2,
  total: 2,
  ai_done: 1,
  ai_total: 2,
  ai_stage: "completed",
  message: "1 of 2 tested controls passed.",
  results: [
    {
      control_id: 1,
      status: "broken",
      decided_by: "code",
      reason: '<script>alert("xss")</script>',
      deterministic_verdict: {
        status: "broken",
        decided_by: "code",
        reason: '<script>alert("xss")</script>',
        evidence: ["attempts=2"],
        confidence: "medium",
        limitations: ["Non-DOM effects cannot be verified."],
      },
      ai_assessment: {
        status: "completed",
        model: "gemma-4-26b-a4b-it",
        explanation: "<b>Untrusted</b> explanation",
        what_happened: "Clicked twice",
        why_verdict: "No diff",
        potential_issue: "Unbound handler",
        suggested_fix: "Bind click listener",
        technical_guidance: "Check console",
        uncertainty: "",
        agrees_with_deterministic: false,
        suggested_status: "unclear",
        disagreement_reason: "Could trigger background beacon",
        error_code: null,
        error_message: null,
      },
      needs_review: true,
      interaction_type: "click",
      initial_url: "https://example.com/app",
      final_url: "https://example.com/app",
      duration_ms: 420,
      before_image: "a.png",
      after_image: "b.png",
      tries: 2,
      diffs: ["<img src=x onerror=alert(1)>"],
      setup_diffs: [],
      actions: [],
      errors: [],
      blocked_request: false,
    },
  ],
  totals: {
    found: 2,
    tested: 1,
    skipped: 1,
    works: 0,
    broken: 1,
    unclear: 0,
    not_found: 0,
    missing: 0,
  },
  missing: [],
  controls: [
    {
      id: 1,
      role: "button",
      name: 'Click "me" <now>',
      box: { x: 0, y: 0, w: 80, h: 30 },
      locator: "#btn",
      disabled: false,
      tag: "button",
      href: null,
      input_type: null,
    },
  ],
  plans: [],
  error: null,
  waiting_for_gemma: false,
};

test("ReportExport escapes HTML and blocks dangerous URL schemes", () => {
  assert.equal(escapeHtml(`<a href="x">'&'</a>`), "&lt;a href=&quot;x&quot;&gt;&#39;&amp;&#39;&lt;/a&gt;");
  assert.equal(sanitizeHrefUrl("javascript:alert(1)"), "");
  assert.equal(sanitizeHrefUrl("https://example.com/ok"), "https://example.com/ok");

  const html = buildHtmlExport(sampleAudit, "2026-12-29T00:00:00Z");
  assert.ok(!html.includes("<script>alert("));
  assert.ok(!html.includes("<img src=x onerror="));
  assert.ok(html.includes("&lt;script&gt;alert(&quot;xss&quot;)&lt;/script&gt;"));
  assert.ok(html.includes("Text-only standalone export"));
});

test("ReportExport builds valid JSON and Markdown fix prompts", () => {
  const jsonReport = buildJsonExport(sampleAudit, null, "2026-12-29T00:00:00Z");
  assert.equal(jsonReport.schemaVersion, "1.0");
  assert.equal(jsonReport.audit.totals.broken, 1);
  assert.equal(jsonReport.audit.results[0].needs_review, true);

  const prompt = buildFixPromptFromAudit(sampleAudit);
  assert.ok(prompt.includes("# Fix Request"));
  assert.ok(prompt.includes("Suggested fix: Bind click listener"));

  const generic = buildFixPrompt({
    title: "Sample",
    summary: "0 of 1 passed",
    issues: [{ controlId: 2, name: "Search", role: "button", status: "broken", reason: "No filter" }],
  });
  assert.ok(generic.includes("#02 Search"));
});

test("history TTL pruning enforces 15 entries and 1-hour expiry", () => {
  const now = 10_000_000;
  const entries: HistoryEntry[] = Array.from({ length: 20 }, (_, i) => ({
    id: `entry-${i}`,
    savedAt: i === 0 ? now - HISTORY_TTL_MS - 10 : now - i * 1000,
    url: `https://example.com/${i}`,
    pageTitle: `Page ${i}`,
    summary: "done",
    auditId: `a-${i}`,
    scanId: `s-${i}`,
    totals: sampleAudit.totals,
    results: [],
    controls: [],
    missing: [],
  }));
  const pruned = pruneHistoryEntries(entries, now);
  assert.equal(pruned.length, HISTORY_MAX_ENTRIES);
  assert.ok(!pruned.some((e) => e.id === "entry-0"));
  assert.equal(pruned[0].id, "entry-1");
});

test("API auth headers enforce HTTPS for BYOK off-localhost and include X-Gemma-Model", () => {
  assert.throws(() =>
    assertSafeTransportForUserKey("http://api.example.com", "https://app.example.com")
  );
  assert.doesNotThrow(() =>
    assertSafeTransportForUserKey("https://api.example.com", "https://app.example.com")
  );
  assert.doesNotThrow(() =>
    assertSafeTransportForUserKey("http://127.0.0.1:8000", "http://localhost:3000")
  );
  const headers = buildAuthHeaders(
    { mode: "user_key", value: "valid-key-123456", model: "gemma-4-31b-it" },
    "https://api.example.com",
    "https://app.example.com"
  );
  assert.equal(headers["X-User-Gemma-Key"], "valid-key-123456");
  assert.equal(headers["X-Gemma-Model"], "gemma-4-31b-it");
  assert.equal(shouldShowSampleLink(new ApiError(429, "rate_limited", "slow down")), true);
  assert.equal(shouldShowSampleLink(new ApiError(400, "bad_url", "invalid")), false);
});
