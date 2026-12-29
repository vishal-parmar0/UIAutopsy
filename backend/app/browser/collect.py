"""Interactive DOM element discovery, section filtering, slices, and pagination (Phase 5)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from app.config import ALLOWED_SECTIONS, MAX_CONTROLS, MAX_PAGE_SLICES
from app.models import Box, Control, SectionType

SUPPORTED_ARIA_ROLES: tuple[str, ...] = (
    "button",
    "link",
    "checkbox",
    "radio",
    "switch",
    "tab",
    "menuitem",
    "combobox",
    "option",
)
MAX_NAME_LENGTH: int = 120
MIN_CONTROL_SIZE_PX: float = 4.0

# Self-contained read-only JS discovery script (never clicks, types, or mutates the DOM).
COLLECT_CONTROLS_JS: str = r"""
() => {
  const MAX_NAME = 120;
  const MIN_SIZE = 4;
  const ALLOWED_ROLES = new Set([
    "button", "link", "checkbox", "radio", "switch",
    "tab", "menuitem", "combobox", "option"
  ]);
  const SELECTOR = [
    "button",
    "a[href]",
    "input",
    "textarea",
    "select",
    '[role="button"]',
    '[role="link"]',
    '[role="checkbox"]',
    '[role="radio"]',
    '[role="switch"]',
    '[role="tab"]',
    '[role="menuitem"]',
    '[role="combobox"]',
    '[role="option"]'
  ].join(",");

  const normalize = (value) => {
    if (!value) return "";
    const collapsed = String(value).replace(/\s+/g, " ").trim();
    return collapsed.length > MAX_NAME ? collapsed.slice(0, MAX_NAME).trim() : collapsed;
  };

  const escapeAttr = (value) => String(value).replace(/\\/g, "\\\\").replace(/"/g, '\\"');

  const isUnique = (selector) => {
    try {
      return document.querySelectorAll(selector).length === 1;
    } catch {
      return false;
    }
  };

  const isHiddenInTree = (el) => {
    let node = el;
    while (node && node.nodeType === 1) {
      if (node.hidden) return true;
      if (node.getAttribute("aria-hidden") === "true") return true;
      const style = window.getComputedStyle(node);
      if (
        style.display === "none" ||
        style.visibility === "hidden" ||
        style.visibility === "collapse"
      ) {
        return true;
      }
      node = node.parentElement;
    }
    return false;
  };

  const isDisabled = (el) => {
    if (el.disabled === true) return true;
    if (el.getAttribute("aria-disabled") === "true") return true;
    if (typeof el.closest === "function" && el.closest("fieldset[disabled]")) return true;
    return false;
  };

  const inferRole = (el, tag, inputType) => {
    const explicit = (el.getAttribute("role") || "").trim().toLowerCase();
    if (ALLOWED_ROLES.has(explicit)) return explicit;
    if (tag === "button") return "button";
    if (tag === "a") return "link";
    if (tag === "select") return "combobox";
    if (tag === "textarea") return "textbox";
    if (tag === "input") {
      if (inputType === "checkbox") return "checkbox";
      if (inputType === "radio") return "radio";
      if (inputType === "search") return "searchbox";
      if (["button", "submit", "reset", "image"].includes(inputType)) return "button";
      if (inputType === "range") return "slider";
      if (inputType === "number") return "spinbutton";
      return "textbox";
    }
    return explicit || tag;
  };

  const getLabelledByText = (el) => {
    const ids = (el.getAttribute("aria-labelledby") || "").trim();
    if (!ids) return "";
    const parts = [];
    for (const id of ids.split(/\s+/)) {
      const target = document.getElementById(id);
      if (target) {
        const text = normalize(target.textContent);
        if (text) parts.push(text);
      }
    }
    return normalize(parts.join(" "));
  };

  const getAssociatedLabelText = (el) => {
    if (!el.labels || el.labels.length === 0) return "";
    const parts = [];
    for (const label of el.labels) {
      const text = normalize(label.textContent);
      if (text) parts.push(text);
    }
    return normalize(parts.join(" "));
  };

  const getOwnImageAlt = (el) => {
    const img = el.querySelector("img[alt]");
    return img ? normalize(img.getAttribute("alt")) : "";
  };

  const computeAccessibleName = (el, tag, inputType) => {
    const ariaLabel = normalize(el.getAttribute("aria-label"));
    if (ariaLabel) return ariaLabel;

    const labelledBy = getLabelledByText(el);
    if (labelledBy) return labelledBy;

    const assocLabel = getAssociatedLabelText(el);
    if (assocLabel) return assocLabel;

    if (tag === "input") {
      if (["button", "submit", "reset"].includes(inputType)) {
        const val = normalize(el.value);
        if (val) return val;
      }
      if (inputType === "image") {
        const alt = normalize(el.getAttribute("alt"));
        if (alt) return alt;
      }
      const placeholder = normalize(el.getAttribute("placeholder"));
      if (placeholder) return placeholder;
      const title = normalize(el.getAttribute("title"));
      if (title) return title;
      const nameAttr = normalize(el.getAttribute("name"));
      if (nameAttr) return nameAttr;
      return "";
    }

    if (tag === "textarea") {
      return (
        normalize(el.getAttribute("placeholder")) ||
        normalize(el.getAttribute("title")) ||
        normalize(el.getAttribute("name")) ||
        ""
      );
    }

    if (tag === "select") {
      return (
        normalize(el.getAttribute("title")) ||
        normalize(el.getAttribute("name")) ||
        ""
      );
    }

    const inner = normalize(el.innerText || el.textContent);
    if (inner) return inner;

    const alt = getOwnImageAlt(el);
    if (alt) return alt;

    const title = normalize(el.getAttribute("title"));
    if (title) return title;

    return "";
  };

  const buildLocator = (el, tag) => {
    if (el.id) {
      const escaped = typeof CSS !== "undefined" && CSS.escape
        ? CSS.escape(el.id)
        : el.id.replace(/([^\w-])/g, "\\$1");
      const idSel = `#${escaped}`;
      if (isUnique(idSel)) return idSel;
    }

    const ariaLabel = normalize(el.getAttribute("aria-label"));
    if (ariaLabel && ariaLabel.length <= 80) {
      const sel = `${tag}[aria-label="${escapeAttr(ariaLabel)}"]`;
      if (isUnique(sel)) return sel;
    }

    const nameAttr = el.getAttribute("name");
    if (nameAttr && nameAttr.length <= 80) {
      const sel = `${tag}[name="${escapeAttr(nameAttr)}"]`;
      if (isUnique(sel)) return sel;
    }

    const segments = [];
    let current = el;
    let depth = 0;
    while (current && current.nodeType === 1 && current !== document.body && depth < 6) {
      const curTag = current.tagName.toLowerCase();
      if (current.id) {
        const escaped = typeof CSS !== "undefined" && CSS.escape
          ? CSS.escape(current.id)
          : current.id.replace(/([^\w-])/g, "\\$1");
        const anchor = `#${escaped}`;
        if (isUnique(anchor)) {
          segments.unshift(anchor);
          break;
        }
      }
      let index = 1;
      let sib = current.previousElementSibling;
      while (sib) {
        if (sib.tagName === current.tagName) index += 1;
        sib = sib.previousElementSibling;
      }
      segments.unshift(`${curTag}:nth-of-type(${index})`);
      current = current.parentElement;
      depth += 1;
    }
    return segments.join(" > ");
  };

  const seen = new Set();
  const items = [];
  const docEl = document.documentElement;
  const body = document.body;
  const scrollX = window.scrollX || docEl.scrollLeft || 0;
  const scrollY = window.scrollY || docEl.scrollTop || 0;
  const viewportWidth = window.innerWidth || docEl.clientWidth || 1280;
  const viewportHeight = window.innerHeight || docEl.clientHeight || 720;
  const pageHeight = Math.max(
    viewportHeight,
    docEl.scrollHeight || 0,
    body ? body.scrollHeight || 0 : 0
  );
  const pageWidth = Math.max(
    viewportWidth,
    docEl.scrollWidth || 0,
    body ? body.scrollWidth || 0 : 0
  );

  const candidates = document.querySelectorAll(SELECTOR);
  for (const el of candidates) {
    if (seen.has(el)) continue;
    seen.add(el);

    const tag = el.tagName.toLowerCase();
    const inputType = tag === "input" ? (el.getAttribute("type") || "text").toLowerCase() : null;
    if (tag === "input" && inputType === "hidden") continue;
    if (isHiddenInTree(el)) continue;

    const rects = el.getClientRects();
    if (!rects || rects.length === 0) continue;
    const rect = el.getBoundingClientRect();
    if (rect.width < MIN_SIZE || rect.height < MIN_SIZE) continue;

    const role = inferRole(el, tag, inputType);
    const name = computeAccessibleName(el, tag, inputType);
    const href = tag === "a" ? el.getAttribute("href") : null;
    const disabled = isDisabled(el);

    items.push({
      tag,
      role,
      name: name || role,
      href,
      input_type: inputType,
      disabled,
      box: {
        x: Math.round((rect.left + scrollX) * 100) / 100,
        y: Math.round((rect.top + scrollY) * 100) / 100,
        w: Math.round(rect.width * 100) / 100,
        h: Math.round(rect.height * 100) / 100,
      },
      locator: buildLocator(el, tag),
    });
  }

  items.sort((a, b) => (a.box.y - b.box.y) || (a.box.x - b.box.x));

  return {
    page_height: Math.round(pageHeight),
    page_width: Math.round(pageWidth),
    viewport_width: Math.round(viewportWidth),
    viewport_height: Math.round(viewportHeight),
    scroll_x: Math.round(scrollX),
    scroll_y: Math.round(scrollY),
    items,
  };
}
"""


@dataclass(frozen=True)
class CapturedSlice:
    """Single viewport slice captured during page scanning (max 3 per scan)."""

    label: str
    y_offset: int
    image_bytes: bytes


@dataclass(frozen=True)
class CollectedBatch:
    """Structured discovery & pagination output matching docs/API_SPECIFICATION.md."""

    controls: list[Control]
    section: SectionType
    batch_offset: int
    requested_offset: int
    total_available_controls: int
    has_more_controls: bool
    omitted_controls: int
    offset_reset: bool = False
    warning: str | None = None
    controls_note: str | None = None


@dataclass(frozen=True)
class PageScanResult:
    """Complete Phase 5 discovery result returned by BrowserManager.scan_page()."""

    url: str
    final_url: str
    page_title: str
    viewport_width: int
    viewport_height: int
    page_height: int
    page_width: int
    section: SectionType
    batch_offset: int
    requested_offset: int
    total_available_controls: int
    has_more_controls: bool
    omitted_controls: int
    offset_reset: bool
    warning: str | None
    controls_note: str | None
    controls: list[Control] = field(default_factory=list)
    slices: list[CapturedSlice] = field(default_factory=list)
    blocked_requests: int = 0


def compute_slice_offsets(
    page_height: int,
    viewport_height: int,
    *,
    max_slices: int = MAX_PAGE_SLICES,
) -> list[tuple[str, int]]:
    """Compute up to 3 distinct Top/Middle/Bottom scroll offsets for viewport slices."""
    if max_slices <= 0:
        return []
    safe_vh = max(1, viewport_height)
    max_scroll = max(0, page_height - safe_vh)

    if max_scroll <= 20 or max_slices == 1:
        return [("Top", 0)]
    if page_height <= safe_vh * 2 or max_slices == 2:
        return [("Top", 0), ("Bottom", max_scroll)]

    middle = max_scroll // 2
    candidates = [("Top", 0), ("Middle", middle), ("Bottom", max_scroll)]
    deduped: list[tuple[str, int]] = []
    seen_offsets: set[int] = set()
    for label, offset in candidates:
        if offset not in seen_offsets:
            deduped.append((label, offset))
            seen_offsets.add(offset)
    return deduped[:max_slices]


def _belongs_to_section(
    box: Box,
    section: SectionType,
    effective_height: int,
) -> bool:
    """Assign each element to exactly one disjoint vertical band using its center Y."""
    if section == "full":
        return True
    third = max(1.0, effective_height / 3.0)
    center_y = box.y + (box.h / 2.0)
    if section == "top":
        return center_y < third
    if section == "middle":
        return third <= center_y < (2.0 * third)
    return center_y >= (2.0 * third)


def parse_collected_controls(
    raw_items: list[dict[str, Any]],
    *,
    section: SectionType = "full",
    page_height: int = 720,
    viewport_height: int = 720,
    batch_offset: int = 0,
    max_controls: int = MAX_CONTROLS,
) -> CollectedBatch:
    """Normalize, section-filter, paginate, and guard offsets for collected DOM controls."""
    if section not in ALLOWED_SECTIONS:
        raise ValueError(f"Unsupported section {section!r}. Allowed: {ALLOWED_SECTIONS}.")
    if max_controls < 1:
        raise ValueError("max_controls must be >= 1.")

    effective_height = max(1, page_height, viewport_height)
    requested_offset = max(0, int(batch_offset))

    normalized: list[dict[str, Any]] = []
    for item in raw_items:
        raw_box = item.get("box") or {}
        try:
            box = Box(
                x=float(raw_box.get("x", 0.0)),
                y=float(raw_box.get("y", 0.0)),
                w=float(raw_box.get("w", 0.0)),
                h=float(raw_box.get("h", 0.0)),
            )
        except (TypeError, ValueError):
            continue
        if box.w < MIN_CONTROL_SIZE_PX or box.h < MIN_CONTROL_SIZE_PX:
            continue
        if not _belongs_to_section(box, section, effective_height):
            continue

        tag = str(item.get("tag") or "button").strip().lower()
        role = str(item.get("role") or tag).strip().lower()
        name = " ".join(str(item.get("name") or role).split())[:MAX_NAME_LENGTH].strip() or role
        href = item.get("href")
        input_type = item.get("input_type")
        locator = str(item.get("locator") or tag).strip() or tag

        normalized.append(
            {
                "tag": tag,
                "role": role,
                "name": name,
                "href": str(href) if href is not None else None,
                "input_type": str(input_type) if input_type is not None else None,
                "disabled": bool(item.get("disabled", False)),
                "box": box,
                "locator": locator,
            }
        )

    normalized.sort(key=lambda entry: (entry["box"].y, entry["box"].x))
    total_available = len(normalized)

    effective_offset = requested_offset
    offset_reset = False
    warning: str | None = None

    if total_available == 0:
        effective_offset = 0
        controls: list[Control] = []
        has_more = False
        omitted = 0
        note = "No visible interactive controls found in this section."
    else:
        if requested_offset >= total_available:
            effective_offset = 0
            offset_reset = True
            warning = (
                f"Requested batch_offset {requested_offset} is out of range for "
                f"{total_available} available control(s); reset to offset 0."
            )

        sliced = normalized[effective_offset : effective_offset + max_controls]
        controls = [
            Control(
                id=idx,
                role=entry["role"],
                name=entry["name"],
                box=entry["box"],
                locator=entry["locator"],
                disabled=entry["disabled"],
                tag=entry["tag"],
                href=entry["href"],
                input_type=entry["input_type"],
            )
            for idx, entry in enumerate(sliced, start=1)
        ]
        has_more = (effective_offset + len(controls)) < total_available
        omitted = max(0, total_available - len(controls))
        start_num = effective_offset + 1
        end_num = effective_offset + len(controls)
        note = (
            f"Showing controls {start_num}–{end_num} of {total_available} "
            f"in section '{section}'."
        )

    return CollectedBatch(
        controls=controls,
        section=section,
        batch_offset=effective_offset,
        requested_offset=requested_offset,
        total_available_controls=total_available,
        has_more_controls=has_more,
        omitted_controls=omitted,
        offset_reset=offset_reset,
        warning=warning,
        controls_note=note,
    )
