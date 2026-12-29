"""DOM/CSS/storage state capture, secret redaction, noise filtering, diffs, and #id outlines."""

from __future__ import annotations

import io
import re
from typing import Any

from PIL import Image, ImageDraw

from app.security import is_sensitive_key, redact_sensitive_text

_TIMESTAMP_RE = re.compile(
    r"\b\d{4}-\d{2}-\d{2}[T\s]\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:?\d{2})?\b"
    r"|\b\d{1,2}:\d{2}:\d{2}(?:\s?[APap][Mm])?\b"
)
_UUID_RE = re.compile(
    r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b",
    re.IGNORECASE,
)

# Read-only DOM snapshot script. Never reads password values or exposes sensitive form data.
CAPTURE_STATE_JS: str = r"""
() => {
  const MAX_TEXT = 1600;
  const MAX_ITEMS = 120;
  const MAX_STORAGE = 40;

  const normalize = (value, limit = 160) => {
    if (value == null) return "";
    const text = String(value).replace(/\s+/g, " ").trim();
    return text.length > limit ? text.slice(0, limit) : text;
  };

  const isVisible = (el) => {
    let cur = el;
    while (cur && cur.nodeType === 1) {
      if (cur.hidden || cur.getAttribute("aria-hidden") === "true") return false;
      const st = window.getComputedStyle(cur);
      if (st.display === "none" || st.visibility === "hidden" || st.visibility === "collapse") {
        return false;
      }
      cur = cur.parentElement;
    }
    const r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0;
  };

  const docEl = document.documentElement;
  const body = document.body;
  const rootStyle = window.getComputedStyle(docEl);
  const bodyStyle = body ? window.getComputedStyle(body) : rootStyle;

  const textBody = normalize(body ? body.innerText || "" : "", MAX_TEXT);

  const labelCounts = Object.create(null);
  const controlStates = {};
  const formValues = {};

  const interactives = Array.from(
    document.querySelectorAll(
      'button, a[href], input, textarea, select, [role="button"], [role="checkbox"], [role="radio"], [role="switch"], [role="tab"], [role="combobox"], [role="option"]'
    )
  ).slice(0, MAX_ITEMS);

  for (const el of interactives) {
    const tag = el.tagName.toLowerCase();
    const type = tag === "input" ? (el.getAttribute("type") || "text").toLowerCase() : "";
    if (tag === "input" && type === "hidden") continue;

    const baseLabel = normalize(
      el.getAttribute("aria-label") ||
        el.id ||
        el.getAttribute("name") ||
        el.getAttribute("placeholder") ||
        el.textContent ||
        tag,
      60
    );
    const baseKey = `${tag}:${baseLabel}`;
    const idx = (labelCounts[baseKey] || 0) + 1;
    labelCounts[baseKey] = idx;
    const key = idx === 1 ? baseKey : `${baseKey}#${idx}`;

    const isPassword = tag === "input" && type === "password";
    const ac = (el.getAttribute("autocomplete") || "").toLowerCase();
    const isSensitiveField = isPassword || ac.includes("password") || ac.includes("cc-") || ac.includes("one-time-code");

    controlStates[key] = {
      visible: isVisible(el),
      disabled: Boolean(el.disabled || el.getAttribute("aria-disabled") === "true"),
      checked: typeof el.checked === "boolean" ? el.checked : null,
      aria_checked: el.getAttribute("aria-checked"),
      aria_pressed: el.getAttribute("aria-pressed"),
      aria_expanded: el.getAttribute("aria-expanded"),
      aria_selected: el.getAttribute("aria-selected"),
      aria_invalid: el.getAttribute("aria-invalid"),
    };

    if (tag === "input" || tag === "textarea" || tag === "select") {
      if (isSensitiveField) {
        formValues[key] = "[redacted]";
      } else if (tag === "input" && (type === "checkbox" || type === "radio")) {
        formValues[key] = el.checked ? "checked" : "unchecked";
      } else {
        formValues[key] = normalize(el.value, 120);
      }
    }
  }

  const dialogs = [];
  const dialogEls = document.querySelectorAll(
    'dialog[open], [role="dialog"], [role="alertdialog"], .modal-backdrop[data-open="true"]'
  );
  for (const d of dialogEls) {
    if (isVisible(d)) {
      dialogs.push(normalize(d.textContent || d.getAttribute("aria-label") || "dialog", 140));
    }
  }

  const feedback = [];
  const feedbackEls = document.querySelectorAll('[role="status"], [role="alert"]');
  for (const f of feedbackEls) {
    if (isVisible(f)) {
      const txt = normalize(f.textContent || "", 140);
      if (txt) feedback.push(txt);
    }
  }

  const localStorageSnap = {};
  try {
    const count = Math.min(window.localStorage.length, MAX_STORAGE);
    for (let i = 0; i < count; i += 1) {
      const k = window.localStorage.key(i);
      if (k != null) {
        localStorageSnap[k] = normalize(window.localStorage.getItem(k), 120);
      }
    }
  } catch {
    // Storage may be inaccessible on opaque origins.
  }

  const listItems = Array.from(document.querySelectorAll("li"))
    .filter((el) => isVisible(el))
    .slice(0, 60)
    .map((el) => normalize(el.textContent || "", 100));

  const headings = Array.from(document.querySelectorAll("h1, h2, h3"))
    .filter((el) => isVisible(el))
    .slice(0, 20)
    .map((el) => normalize(el.textContent || "", 100));

  const invalidCount = document.querySelectorAll(":invalid").length;

  return {
    url: window.location.href,
    title: normalize(document.title || "", 160),
    theme: {
      data_theme: docEl.getAttribute("data-theme") || "",
      html_class: normalize(docEl.className || "", 120),
      body_class: normalize(body ? body.className || "" : "", 120),
      html_bg: rootStyle.backgroundColor,
      body_bg: bodyStyle.backgroundColor,
      body_color: bodyStyle.color,
    },
    text: textBody,
    headings,
    list_items: listItems,
    dialogs,
    feedback,
    invalid_count: invalidCount,
    control_states: controlStates,
    form_values: formValues,
    local_storage: localStorageSnap,
  };
}
"""


def _normalize_dynamic_noise(text: str) -> str:
    """Strip pure timestamps and UUIDs before comparing text for deterministic diffs."""
    cleaned = _TIMESTAMP_RE.sub("<ts>", text)
    cleaned = _UUID_RE.sub("<uuid>", cleaned)
    return " ".join(cleaned.split())


def redact_state_snapshot(snapshot: dict[str, Any]) -> dict[str, Any]:
    """Return a copy of a captured state snapshot with sensitive storage keys/JWTs redacted."""
    clean = dict(snapshot)
    raw_storage = snapshot.get("local_storage") or {}
    redacted_storage: dict[str, str] = {}
    if isinstance(raw_storage, dict):
        for key, value in raw_storage.items():
            key_str = str(key)
            val_str = str(value) if value is not None else ""
            if is_sensitive_key(key_str):
                redacted_storage[key_str] = "[redacted]"
            else:
                redacted_storage[key_str] = redact_sensitive_text(val_str)
    clean["local_storage"] = redacted_storage

    raw_values = snapshot.get("form_values") or {}
    redacted_values: dict[str, str] = {}
    if isinstance(raw_values, dict):
        for key, value in raw_values.items():
            key_str = str(key)
            val_str = str(value) if value is not None else ""
            if val_str == "[redacted]" or is_sensitive_key(key_str):
                redacted_values[key_str] = "[redacted]"
            else:
                redacted_values[key_str] = redact_sensitive_text(val_str)
    clean["form_values"] = redacted_values

    if isinstance(snapshot.get("text"), str):
        clean["text"] = redact_sensitive_text(snapshot["text"])
    return clean


def detect_idle_noise(snap_a: dict[str, Any], snap_b: dict[str, Any]) -> set[str]:
    """Identify state keys that mutate spontaneously while the page is idle."""
    noise: set[str] = set()
    a = redact_state_snapshot(snap_a)
    b = redact_state_snapshot(snap_b)

    if _normalize_dynamic_noise(str(a.get("text", ""))) != _normalize_dynamic_noise(
        str(b.get("text", ""))
    ):
        noise.add("text")
    if a.get("title") != b.get("title"):
        noise.add("title")
    if a.get("theme") != b.get("theme"):
        noise.add("theme")
    if a.get("dialogs") != b.get("dialogs"):
        noise.add("dialogs")
    if a.get("feedback") != b.get("feedback"):
        noise.add("feedback")
    if a.get("list_items") != b.get("list_items"):
        noise.add("list_items")
    if a.get("headings") != b.get("headings"):
        noise.add("headings")
    if a.get("invalid_count") != b.get("invalid_count"):
        noise.add("invalid_count")

    a_ctrls = a.get("control_states") or {}
    b_ctrls = b.get("control_states") or {}
    for key in set(a_ctrls) | set(b_ctrls):
        if a_ctrls.get(key) != b_ctrls.get(key):
            noise.add(f"ctrl:{key}")

    a_vals = a.get("form_values") or {}
    b_vals = b.get("form_values") or {}
    for key in set(a_vals) | set(b_vals):
        if a_vals.get(key) != b_vals.get(key):
            noise.add(f"form:{key}")

    a_ls = a.get("local_storage") or {}
    b_ls = b.get("local_storage") or {}
    for key in set(a_ls) | set(b_ls):
        if a_ls.get(key) != b_ls.get(key):
            noise.add(f"ls:{key}")

    return noise


def compute_state_diff(
    before_snap: dict[str, Any],
    after_snap: dict[str, Any],
    *,
    noise: set[str] | None = None,
    events: dict[str, list[str]] | None = None,
) -> list[str]:
    """Produce deterministic, human-readable state diffs with idle noise removed."""
    ignored = noise or set()
    before = redact_state_snapshot(before_snap)
    after = redact_state_snapshot(after_snap)
    diffs: list[str] = []

    if before.get("url") != after.get("url"):
        diffs.append(f"URL changed: {before.get('url')} -> {after.get('url')}")

    if "title" not in ignored and before.get("title") != after.get("title"):
        diffs.append(f"Title changed: {before.get('title')!r} -> {after.get('title')!r}")

    if "theme" not in ignored and before.get("theme") != after.get("theme"):
        b_theme = before.get("theme") or {}
        a_theme = after.get("theme") or {}
        for field in ("data_theme", "html_class", "body_class", "html_bg", "body_bg", "body_color"):
            if b_theme.get(field) != a_theme.get(field):
                diffs.append(
                    f"Theme/style {field} changed: {b_theme.get(field)!r} -> {a_theme.get(field)!r}"
                )

    if "dialogs" not in ignored and before.get("dialogs") != after.get("dialogs"):
        b_dialogs = before.get("dialogs") or []
        a_dialogs = after.get("dialogs") or []
        if len(a_dialogs) > len(b_dialogs):
            diffs.append(f"Dialog opened: {a_dialogs[-1]!r}")
        elif len(a_dialogs) < len(b_dialogs):
            diffs.append("Dialog closed")
        else:
            diffs.append("Dialog content changed")

    if "feedback" not in ignored and before.get("feedback") != after.get("feedback"):
        a_fb = after.get("feedback") or []
        b_fb = before.get("feedback") or []
        added = [item for item in a_fb if item not in b_fb]
        if added:
            diffs.append(f"Status/feedback updated: {added[0]!r}")
        else:
            diffs.append("Status/feedback text changed")

    if "invalid_count" not in ignored and before.get("invalid_count") != after.get("invalid_count"):
        diffs.append(
            f"Validation invalid count changed: {before.get('invalid_count')} -> {after.get('invalid_count')}"
        )

    if "list_items" not in ignored and before.get("list_items") != after.get("list_items"):
        b_items = list(before.get("list_items") or [])
        a_items = list(after.get("list_items") or [])
        if len(a_items) != len(b_items):
            diffs.append(f"List item count changed: {len(b_items)} -> {len(a_items)}")
        removed = [item for item in b_items if item not in a_items]
        added = [item for item in a_items if item not in b_items]
        for item in removed[:3]:
            diffs.append(f"Removed item: {item!r}")
        for item in added[:3]:
            diffs.append(f"Added item: {item!r}")

    if "headings" not in ignored and before.get("headings") != after.get("headings"):
        diffs.append("Visible headings changed")

    b_ctrls = before.get("control_states") or {}
    a_ctrls = after.get("control_states") or {}
    for key in sorted(set(b_ctrls) | set(a_ctrls)):
        if f"ctrl:{key}" in ignored:
            continue
        b_state = b_ctrls.get(key)
        a_state = a_ctrls.get(key)
        if b_state == a_state:
            continue
        if b_state is None:
            diffs.append(f"Control appeared: {key}")
            continue
        if a_state is None:
            diffs.append(f"Control removed: {key}")
            continue
        for attr in (
            "visible",
            "disabled",
            "checked",
            "aria_checked",
            "aria_pressed",
            "aria_expanded",
            "aria_selected",
            "aria_invalid",
        ):
            if b_state.get(attr) != a_state.get(attr):
                diffs.append(
                    f"Control {key} {attr} changed: {b_state.get(attr)!r} -> {a_state.get(attr)!r}"
                )

    b_vals = before.get("form_values") or {}
    a_vals = after.get("form_values") or {}
    for key in sorted(set(b_vals) | set(a_vals)):
        if f"form:{key}" in ignored:
            continue
        if b_vals.get(key) != a_vals.get(key):
            diffs.append(f"Form value {key} changed: {b_vals.get(key)!r} -> {a_vals.get(key)!r}")

    b_ls = before.get("local_storage") or {}
    a_ls = after.get("local_storage") or {}
    for key in sorted(set(b_ls) | set(a_ls)):
        if f"ls:{key}" in ignored:
            continue
        if b_ls.get(key) != a_ls.get(key):
            diffs.append(f"localStorage {key} changed: {b_ls.get(key)!r} -> {a_ls.get(key)!r}")

    if "text" not in ignored:
        b_norm = _normalize_dynamic_noise(str(before.get("text", "")))
        a_norm = _normalize_dynamic_noise(str(after.get("text", "")))
        if b_norm != a_norm and not any(
            prefix in d
            for d in diffs
            for prefix in ("Dialog ", "List item count", "Removed item", "Added item", "Status/feedback")
        ):
            diffs.append("Visible text content changed")

    if events:
        for dlg in events.get("dialogs", []):
            diffs.append(f"Browser dialog: {dlg}")
        for dl in events.get("downloads", []):
            diffs.append(f"Download triggered: {dl}")
        for tab in events.get("new_tabs", []):
            diffs.append(f"New tab opened: {tab}")

    return diffs


def draw_control_outline(
    png_bytes: bytes,
    box: dict[str, float] | None,
    control_id: int,
    *,
    color: tuple[int, int, int] = (233, 182, 59),
) -> bytes:
    """Draw a high-contrast bounding box and #id badge onto a viewport PNG."""
    if not png_bytes or not box:
        return png_bytes
    try:
        with Image.open(io.BytesIO(png_bytes)) as raw:
            image = raw.convert("RGB")
            draw = ImageDraw.Draw(image)
            w, h = image.size
            x1 = max(0, min(w - 1, int(round(box.get("x", 0)))))
            y1 = max(0, min(h - 1, int(round(box.get("y", 0)))))
            x2 = max(x1 + 1, min(w - 1, int(round(box.get("x", 0) + box.get("w", 0)))))
            y2 = max(y1 + 1, min(h - 1, int(round(box.get("y", 0) + box.get("h", 0)))))
            draw.rectangle([x1, y1, x2, y2], outline=color, width=3)
            label = f"#{control_id}"
            badge_w = max(24, len(label) * 8 + 8)
            badge_h = 18
            by1 = max(0, y1 - badge_h)
            bx2 = min(w - 1, x1 + badge_w)
            draw.rectangle([x1, by1, bx2, by1 + badge_h], fill=color)
            draw.text((x1 + 4, by1 + 3), label, fill=(16, 16, 16))
            out = io.BytesIO()
            image.save(out, format="PNG")
            return out.getvalue()
    except Exception:
        return png_bytes
