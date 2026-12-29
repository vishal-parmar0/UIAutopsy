from __future__ import annotations

import io
import re
from collections import Counter
from dataclasses import dataclass, field
from typing import Any

from PIL import Image, ImageDraw

from app.models import Box

SENSITIVE_STORAGE_KEY_RE = re.compile(
    r"(token|auth|session|jwt|secret|password|passwd|api[_-]?key|cookie|credential|csrf|bearer)",
    re.IGNORECASE,
)
JWT_LIKE_RE = re.compile(r"^eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.")


def _redact_storage_value(key: str, value: str) -> str:
    if not value:
        return value
    if SENSITIVE_STORAGE_KEY_RE.search(key) or JWT_LIKE_RE.match(value):
        return "[redacted]"
    return value


@dataclass
class StateSnapshot:
    url: str = ""
    title: str = ""
    visible_text: str = ""
    form_values: dict[str, str] = field(default_factory=dict)
    control_states: dict[str, str] = field(default_factory=dict)
    body_style: dict[str, str] = field(default_factory=dict)
    element_styles: dict[str, str] = field(default_factory=dict)
    local_storage: dict[str, str] = field(default_factory=dict)
    dialogs: list[str] = field(default_factory=list)
    downloads: list[str] = field(default_factory=list)
    new_tabs: list[str] = field(default_factory=list)
    network_requests: list[str] = field(default_factory=list)
    console_errors: list[str] = field(default_factory=list)
    page_errors: list[str] = field(default_factory=list)
    modals_visible: list[str] = field(default_factory=list)


def _normalize_lines(text: str) -> list[str]:
    return [line.strip() for line in text.splitlines() if line.strip()]


def _line_noise_pattern(line: str) -> str:
    """Normalize digits so ticking clocks/counters match across idle samples."""
    return re.sub(r"\d+", "#", line.strip())


def detect_idle_noise(snap_a: StateSnapshot, snap_b: StateSnapshot) -> dict[str, set[str]]:
    """Find text lines, numeric patterns, style values, or storage keys that mutate without any click."""
    noise: dict[str, set[str]] = {
        "text_lines": set(),
        "text_patterns": set(),
        "body_keys": set(),
        "style_keys": set(),
        "storage_keys": set(),
        "form_keys": set(),
        "control_keys": set(),
    }
    lines_a = set(_normalize_lines(snap_a.visible_text))
    lines_b = set(_normalize_lines(snap_b.visible_text))
    changed = lines_a ^ lines_b
    noise["text_lines"].update(changed)
    for line in changed:
        # Only generalize lines containing digits (clocks, live timers, counters).
        if re.search(r"\d", line):
            noise["text_patterns"].add(_line_noise_pattern(line))

    for k in set(snap_a.body_style) | set(snap_b.body_style):
        if snap_a.body_style.get(k) != snap_b.body_style.get(k):
            noise["body_keys"].add(k)

    for k in set(snap_a.element_styles) | set(snap_b.element_styles):
        if snap_a.element_styles.get(k) != snap_b.element_styles.get(k):
            noise["style_keys"].add(k)

    for k in set(snap_a.local_storage) | set(snap_b.local_storage):
        if snap_a.local_storage.get(k) != snap_b.local_storage.get(k):
            noise["storage_keys"].add(k)

    for k in set(snap_a.form_values) | set(snap_b.form_values):
        if snap_a.form_values.get(k) != snap_b.form_values.get(k):
            noise["form_keys"].add(k)

    for k in set(snap_a.control_states) | set(snap_b.control_states):
        if snap_a.control_states.get(k) != snap_b.control_states.get(k):
            noise["control_keys"].add(k)

    return noise


def compute_state_diff(
    before: StateSnapshot,
    after: StateSnapshot,
    noise: dict[str, set[str]] | None = None,
) -> list[str]:
    """Return human-readable list of observable differences between two snapshots."""
    n = noise or {}
    text_noise = n.get("text_lines", set())
    body_noise = n.get("body_keys", set())
    style_noise = n.get("style_keys", set())
    storage_noise = n.get("storage_keys", set())
    form_noise = n.get("form_keys", set())
    control_noise = n.get("control_keys", set())

    diffs: list[str] = []

    if before.url != after.url:
        diffs.append(f"URL changed from '{before.url}' to '{after.url}'")

    if before.title != after.title:
        diffs.append(f"Page title changed from '{before.title}' to '{after.title}'")

    # Visible modals/dialogs
    before_modals = set(before.modals_visible)
    after_modals = set(after.modals_visible)
    for m in sorted(after_modals - before_modals):
        diffs.append(f"Modal/dialog appeared: '{m[:160]}'")
    for m in sorted(before_modals - after_modals):
        diffs.append(f"Modal/dialog closed: '{m[:160]}'")

    # Visible text lines added / removed (ignoring idle noise)
    text_patterns = n.get("text_patterns", set())

    def _is_noise_line(line: str) -> bool:
        return line in text_noise or (bool(text_patterns) and _line_noise_pattern(line) in text_patterns)

    lines_before = [line for line in _normalize_lines(before.visible_text) if not _is_noise_line(line)]
    lines_after = [line for line in _normalize_lines(after.visible_text) if not _is_noise_line(line)]
    # Track multiplicity so duplicate text rows (like repeated "Delete" buttons) count properly.
    c_before = Counter(lines_before)
    c_after = Counter(lines_after)
    removed = list((c_before - c_after).elements())
    added = list((c_after - c_before).elements())
    if removed:
        sample = "; ".join(f"'{s[:80]}'" for s in removed[:8])
        diffs.append(f"Text removed ({len(removed)} line(s)): {sample}")
    if added:
        sample = "; ".join(f"'{s[:80]}'" for s in added[:8])
        diffs.append(f"Text added ({len(added)} line(s)): {sample}")

    # Body styles / classes
    for k in sorted(set(before.body_style) | set(after.body_style)):
        if k in body_noise:
            continue
        bv = before.body_style.get(k, "")
        av = after.body_style.get(k, "")
        if bv != av:
            diffs.append(f"Body style '{k}' changed from '{bv}' to '{av}'")

    # Form values
    for k in sorted(set(before.form_values) | set(after.form_values)):
        if k in form_noise:
            continue
        bv = before.form_values.get(k, "")
        av = after.form_values.get(k, "")
        if bv != av:
            diffs.append(f"Form value '{k}' changed from '{bv[:60]}' to '{av[:60]}'")

    # Control states (checked/expanded/disabled/aria-pressed/aria-selected)
    for k in sorted(set(before.control_states) | set(after.control_states)):
        if k in control_noise:
            continue
        bv = before.control_states.get(k, "")
        av = after.control_states.get(k, "")
        if bv != av:
            diffs.append(f"Control state '{k}' changed from '{bv}' to '{av}'")

    # Key element classes/styles
    changed_styles = 0
    for k in sorted(set(before.element_styles) | set(after.element_styles)):
        if k in style_noise:
            continue
        bv = before.element_styles.get(k, "")
        av = after.element_styles.get(k, "")
        if bv != av:
            if changed_styles < 6:
                diffs.append(f"Element style '{k}' changed from '{bv[:80]}' to '{av[:80]}'")
            changed_styles += 1

    # Local storage (redact sensitive keys / JWT-like values before reporting or sending to Gemma)
    for k in sorted(set(before.local_storage) | set(after.local_storage)):
        if k in storage_noise:
            continue
        raw_b = before.local_storage.get(k, "")
        raw_a = after.local_storage.get(k, "")
        if raw_b != raw_a:
            bv = _redact_storage_value(k, raw_b)
            av = _redact_storage_value(k, raw_a)
            if bv == "[redacted]" and av == "[redacted]":
                diffs.append(f"localStorage['{k}'] changed ([redacted])")
            else:
                diffs.append(f"localStorage['{k}'] changed from '{bv[:60]}' to '{av[:60]}'")

    # Browser dialogs (alert/confirm/prompt)
    new_dialogs = after.dialogs[len(before.dialogs):]
    for msg in new_dialogs:
        diffs.append(f"Browser dialog shown: '{msg[:120]}'")

    # Downloads
    new_downloads = after.downloads[len(before.downloads):]
    for name in new_downloads:
        diffs.append(f"Download triggered: '{name[:100]}'")

    # New tabs
    new_tabs = after.new_tabs[len(before.new_tabs):]
    for tab_url in new_tabs:
        diffs.append(f"New tab opened: '{tab_url[:140]}'")

    # Network requests (only meaningful API/fetch/XHR calls)
    new_reqs = after.network_requests[len(before.network_requests):]
    if new_reqs:
        sample = "; ".join(r[:100] for r in new_reqs[:5])
        diffs.append(f"Network requests ({len(new_reqs)}): {sample}")

    # Console/page errors
    new_console = after.console_errors[len(before.console_errors):]
    if new_console:
        diffs.append(f"Console errors ({len(new_console)}): {new_console[0][:140]}")

    new_page_errs = after.page_errors[len(before.page_errors):]
    if new_page_errs:
        diffs.append(f"Page errors ({len(new_page_errs)}): {new_page_errs[0][:140]}")

    return diffs


def draw_control_outline(image_bytes: bytes, box: Box, label: str | None = None) -> bytes:
    """Draw a clear high-contrast outline around the tested control."""
    with Image.open(io.BytesIO(image_bytes)) as img:
        rgb = img.convert("RGB")
        draw = ImageDraw.Draw(rgb)
        pad = 4
        x1 = max(0, int(box.x) - pad)
        y1 = max(0, int(box.y) - pad)
        x2 = min(rgb.width - 1, int(box.x + box.w) + pad)
        y2 = min(rgb.height - 1, int(box.y + box.h) + pad)
        if x2 > x1 and y2 > y1:
            draw.rectangle([x1, y1, x2, y2], outline=(220, 38, 38), width=3)
            if label:
                tag_w = max(24, len(label) * 8 + 10)
                tag_y1 = max(0, y1 - 20)
                tag_y2 = tag_y1 + 20
                draw.rectangle([x1, tag_y1, min(rgb.width - 1, x1 + tag_w), tag_y2], fill=(220, 38, 38))
                draw.text((x1 + 5, tag_y1 + 4), label, fill=(255, 255, 255))
        out = io.BytesIO()
        rgb.save(out, format="PNG", optimize=True)
        return out.getvalue()


def draw_numbered_overlays(image_bytes: bytes, items: list[tuple[int, Box]]) -> bytes:
    """Draw numbered outlines on the review screenshot."""
    with Image.open(io.BytesIO(image_bytes)) as img:
        rgb = img.convert("RGB")
        draw = ImageDraw.Draw(rgb)
        for cid, box in items:
            if box.y + box.h < 0 or box.y > rgb.height:
                continue
            x1 = max(0, int(box.x) - 2)
            y1 = max(0, int(box.y) - 2)
            x2 = min(rgb.width - 1, int(box.x + box.w) + 2)
            y2 = min(rgb.height - 1, int(box.y + box.h) + 2)
            if x2 <= x1 or y2 <= y1:
                continue
            draw.rectangle([x1, y1, x2, y2], outline=(29, 78, 216), width=2)
            label = str(cid)
            bw = 10 + len(label) * 8
            by1 = max(0, y1 - 18)
            draw.rectangle([x1, by1, min(rgb.width - 1, x1 + bw), by1 + 18], fill=(29, 78, 216))
            draw.text((x1 + 5, by1 + 3), label, fill=(255, 255, 255))
        out = io.BytesIO()
        rgb.save(out, format="PNG", optimize=True)
        return out.getvalue()


def resize_image_for_model(
    image_bytes: bytes,
    max_width: int = 768,
    quality: int = 72,
) -> tuple[bytes, str]:
    """Resize large screenshots before sending to Gemma 4 to reduce payload and latency."""
    with Image.open(io.BytesIO(image_bytes)) as img:
        rgb = img.convert("RGB")
        if rgb.width > max_width:
            ratio = max_width / float(rgb.width)
            new_h = max(1, int(rgb.height * ratio))
            rgb = rgb.resize((max_width, new_h), Image.Resampling.LANCZOS)
        out = io.BytesIO()
        rgb.save(out, format="JPEG", quality=quality, optimize=True)
        return out.getvalue(), "image/jpeg"


def snapshot_from_js(raw: dict[str, Any]) -> StateSnapshot:
    return StateSnapshot(
        url=str(raw.get("url", "")),
        title=str(raw.get("title", "")),
        visible_text=str(raw.get("visible_text", "")),
        form_values={str(k): str(v) for k, v in (raw.get("form_values") or {}).items()},
        control_states={str(k): str(v) for k, v in (raw.get("control_states") or {}).items()},
        body_style={str(k): str(v) for k, v in (raw.get("body_style") or {}).items()},
        element_styles={str(k): str(v) for k, v in (raw.get("element_styles") or {}).items()},
        local_storage={str(k): str(v) for k, v in (raw.get("local_storage") or {}).items()},
        modals_visible=[str(x) for x in (raw.get("modals_visible") or [])],
    )


CAPTURE_STATE_JS = r"""
() => {
  const safeText = (s, max = 4000) => (s || "").replace(/\u00a0/g, " ").trim().slice(0, max);

  const formValues = {};
  document.querySelectorAll("input, textarea, select").forEach((el, idx) => {
    const key = el.id ? "#" + el.id : (el.name || el.getAttribute("aria-label") || `${el.tagName.toLowerCase()}[${idx}]`);
    if (el.type === "checkbox" || el.type === "radio") {
      formValues[key] = el.checked ? "checked" : "unchecked";
    } else if (el.type !== "password") {
      formValues[key] = String(el.value || "").slice(0, 200);
    }
  });

  const controlStates = {};
  const labelCounts = {};
  document.querySelectorAll("button, a, input, select, [role='tab'], [role='switch'], [role='checkbox'], [role='button'], [aria-expanded], [aria-pressed], [aria-selected]").forEach((el, idx) => {
    const baseLabel = (el.getAttribute("aria-label") || el.id || el.textContent || "").trim().slice(0, 40) || `${el.tagName.toLowerCase()}[${idx}]`;
    const seen = (labelCounts[baseLabel] || 0) + 1;
    labelCounts[baseLabel] = seen;
    const label = seen === 1 ? baseLabel : `${baseLabel} #${seen}`;
    const parts = [];
    if (el.disabled) parts.push("disabled=true");
    if (el.getAttribute("aria-expanded") !== null) parts.push("expanded=" + el.getAttribute("aria-expanded"));
    if (el.getAttribute("aria-pressed") !== null) parts.push("pressed=" + el.getAttribute("aria-pressed"));
    if (el.getAttribute("aria-selected") !== null) parts.push("selected=" + el.getAttribute("aria-selected"));
    if (el.type === "checkbox" || el.type === "radio") parts.push("checked=" + el.checked);
    if (parts.length > 0) {
      controlStates[label] = parts.join(",");
    }
  });

  const bodyCS = window.getComputedStyle(document.body);
  const htmlEl = document.documentElement;
  const bodyStyle = {
    bodyClass: document.body.className || "",
    htmlClass: htmlEl.className || "",
    backgroundColor: bodyCS.backgroundColor || "",
    color: bodyCS.color || "",
    dataTheme: document.body.getAttribute("data-theme") || htmlEl.getAttribute("data-theme") || ""
  };

  const elementStyles = {};
  const styleNodes = document.querySelectorAll("main, header, nav, section, article, ul, .app, .card, .modal, .modal-backdrop, button[aria-selected], button.active, [role='dialog']");
  let sCount = 0;
  styleNodes.forEach((el, idx) => {
    if (sCount >= 40) return;
    const cs = window.getComputedStyle(el);
    const key = el.id ? "#" + el.id : `${el.tagName.toLowerCase()}.${(el.className || "").toString().trim().split(/\s+/)[0] || idx}`;
    elementStyles[key] = `cls=${el.className}|disp=${cs.display}|vis=${cs.visibility}|bg=${cs.backgroundColor}|color=${cs.color}|hidden=${el.hidden}`;
    sCount++;
  });

  const localStorageMap = {};
  const sensitiveKeyRe = /(token|auth|session|jwt|secret|password|passwd|api[_-]?key|cookie|credential|csrf|bearer)/i;
  const jwtLikeRe = /^eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\./;
  try {
    for (let i = 0; i < Math.min(localStorage.length, 30); i++) {
      const k = localStorage.key(i);
      if (k !== null) {
        const rawVal = String(localStorage.getItem(k) || "").slice(0, 200);
        localStorageMap[k] = (sensitiveKeyRe.test(k) || jwtLikeRe.test(rawVal)) ? "[redacted]" : rawVal;
      }
    }
  } catch (e) {}

  const modalsVisible = [];
  document.querySelectorAll("[role='dialog'], [role='alertdialog'], dialog[open], .modal-backdrop, .modal").forEach((el) => {
    if (el.hidden) return;
    const cs = window.getComputedStyle(el);
    if (cs.display === "none" || cs.visibility === "hidden" || parseFloat(cs.opacity || "1") === 0) return;
    const rect = el.getBoundingClientRect();
    if (rect.width > 10 && rect.height > 10) {
      modalsVisible.push(safeText(el.innerText, 240));
    }
  });

  return {
    url: location.href,
    title: document.title || "",
    visible_text: safeText(document.body ? document.body.innerText : "", 6000),
    form_values: formValues,
    control_states: controlStates,
    body_style: bodyStyle,
    element_styles: elementStyles,
    local_storage: localStorageMap,
    modals_visible: modalsVisible
  };
}
"""
