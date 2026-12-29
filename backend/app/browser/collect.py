from __future__ import annotations

from app.config import MAX_CONTROLS
from app.models import Box, Control

COLLECT_CONTROLS_JS = r"""
(opts) => {
  const maxControls = (typeof opts === "number" ? opts : (opts && opts.maxControls)) || 30;
  const batchOffset = (opts && typeof opts === "object" && opts.offset) ? opts.offset : 0;
  const section = (opts && typeof opts === "object" && opts.section) ? String(opts.section) : "full";
  const INTERACTIVE_ROLES = new Set([
    "button", "link", "tab", "switch", "checkbox", "radio", "menuitem", "option", "textbox", "searchbox"
  ]);

  const isVisible = (el) => {
    if (!el || el.nodeType !== 1) return false;
    if (el.hasAttribute("hidden")) return false;
    if (el.closest("[hidden], [aria-hidden='true']")) return false;
    const cs = window.getComputedStyle(el);
    if (cs.display === "none" || cs.visibility === "hidden" || parseFloat(cs.opacity || "1") === 0) return false;
    const rect = el.getBoundingClientRect();
    if (rect.width < 6 || rect.height < 6) return false;
    const docTop = rect.top + window.scrollY;
    if (docTop + rect.height < -50 || docTop > 30000) return false;
    return true;
  };

  const isInteractive = (el) => {
    const tag = el.tagName.toLowerCase();
    const role = (el.getAttribute("role") || "").toLowerCase();
    const type = (el.getAttribute("type") || "").toLowerCase();

    if (tag === "button" || tag === "summary" || tag === "select" || tag === "textarea") return true;
    if (tag === "a" && (el.hasAttribute("href") || el.getAttribute("role") === "button")) return true;
    if (tag === "input") {
      if (type === "hidden" || type === "password") return false;
      return true;
    }
    if (INTERACTIVE_ROLES.has(role)) return true;
    if (el.hasAttribute("onclick")) return true;
    const cs = window.getComputedStyle(el);
    if (cs.cursor === "pointer" && tag !== "html" && tag !== "body" && tag !== "label") {
      return true;
    }
    return false;
  };

  const getRole = (el) => {
    const explicit = (el.getAttribute("role") || "").toLowerCase();
    if (explicit) return explicit;
    const tag = el.tagName.toLowerCase();
    const type = (el.getAttribute("type") || "").toLowerCase();
    if (tag === "button") return "button";
    if (tag === "a") return "link";
    if (tag === "textarea") return "textbox";
    if (tag === "select") return "combobox";
    if (tag === "input") {
      if (type === "checkbox") return "checkbox";
      if (type === "radio") return "radio";
      if (type === "button" || type === "submit" || type === "reset") return "button";
      if (type === "search") return "searchbox";
      return "textbox";
    }
    return "button";
  };

  const getName = (el) => {
    const aria = el.getAttribute("aria-label");
    if (aria && aria.trim()) return aria.trim().slice(0, 80);

    const labelledBy = el.getAttribute("aria-labelledby");
    if (labelledBy) {
      const ref = document.getElementById(labelledBy);
      if (ref && ref.innerText.trim()) return ref.innerText.trim().slice(0, 80);
    }

    const title = el.getAttribute("title");
    const tag = el.tagName.toLowerCase();
    if (tag === "input" || tag === "textarea") {
      if (el.placeholder && el.placeholder.trim()) return el.placeholder.trim().slice(0, 80);
      if (el.id) {
        const lbl = document.querySelector(`label[for="${CSS.escape(el.id)}"]`);
        if (lbl && lbl.innerText.trim()) return lbl.innerText.trim().slice(0, 80);
      }
      if (el.value && ["button", "submit", "reset"].includes((el.type || "").toLowerCase())) {
        return el.value.trim().slice(0, 80);
      }
      if (title && title.trim()) return title.trim().slice(0, 80);
      return el.name || el.id || tag;
    }

    const txt = (el.innerText || el.textContent || "").replace(/\s+/g, " ").trim();
    if (txt) return txt.slice(0, 80);
    if (title && title.trim()) return title.trim().slice(0, 80);
    const img = el.querySelector("img[alt]");
    if (img && img.alt.trim()) return img.alt.trim().slice(0, 80);
    return el.id || tag;
  };

  const buildLocator = (el) => {
    if (el.id) {
      const idSel = "#" + CSS.escape(el.id);
      if (document.querySelectorAll(idSel).length === 1) return idSel;
    }
    const testId = el.getAttribute("data-testid");
    if (testId) {
      const sel = `[data-testid="${CSS.escape(testId)}"]`;
      if (document.querySelectorAll(sel).length === 1) return sel;
    }
    const aria = el.getAttribute("aria-label");
    if (aria) {
      const sel = `${el.tagName.toLowerCase()}[aria-label="${CSS.escape(aria)}"]`;
      if (document.querySelectorAll(sel).length === 1) return sel;
    }
    const parts = [];
    let cur = el;
    while (cur && cur.nodeType === 1 && cur !== document.body && parts.length < 6) {
      if (cur.id) {
        const idSel = "#" + CSS.escape(cur.id);
        if (document.querySelectorAll(idSel).length === 1) {
          parts.unshift(idSel);
          break;
        }
      }
      const tag = cur.tagName.toLowerCase();
      let nth = 1;
      let sib = cur.previousElementSibling;
      while (sib) {
        if (sib.tagName.toLowerCase() === tag) nth++;
        sib = sib.previousElementSibling;
      }
      parts.unshift(`${tag}:nth-of-type(${nth})`);
      cur = cur.parentElement;
    }
    return parts.join(" > ");
  };

  const all = Array.from(document.querySelectorAll("*"));
  const candidates = all.filter((el) => isVisible(el) && isInteractive(el));

  // Deduplicate nested interactive elements (e.g. a clickable div wrapping a button).
  const candidateSet = new Set(candidates);
  const deduped = candidates.filter((el) => {
    const tag = el.tagName.toLowerCase();
    // Never keep a generic wrapper that contains an explicit interactive child.
    if (tag !== "button" && tag !== "a" && tag !== "input" && tag !== "select" && tag !== "textarea") {
      for (const child of el.querySelectorAll("button, a[href], input, select, textarea, [role='button'], [role='checkbox'], [role='tab']")) {
        if (candidateSet.has(child)) return false;
      }
    }
    return true;
  });

  // Sort top-to-bottom, left-to-right in document coordinates for natural numbering.
  const scrollHeight = Math.max(
    document.documentElement ? document.documentElement.scrollHeight : 0,
    document.body ? document.body.scrollHeight : 0,
    window.innerHeight
  );
  deduped.sort((a, b) => {
    const ra = a.getBoundingClientRect();
    const rb = b.getBoundingClientRect();
    const ya = ra.top + window.scrollY;
    const yb = rb.top + window.scrollY;
    if (Math.abs(ya - yb) > 10) return ya - yb;
    return (ra.left + window.scrollX) - (rb.left + window.scrollX);
  });

  // Apply optional vertical band filter for large landing pages.
  let yMin = -50;
  let yMax = scrollHeight + 100;
  if (section === "top") {
    yMin = -50;
    yMax = Math.ceil(scrollHeight / 3);
  } else if (section === "middle") {
    yMin = Math.floor(scrollHeight / 3);
    yMax = Math.ceil((scrollHeight * 2) / 3);
  } else if (section === "bottom") {
    yMin = Math.floor((scrollHeight * 2) / 3);
    yMax = scrollHeight + 100;
  }

  const scoped = deduped.filter((el) => {
    const r = el.getBoundingClientRect();
    const centerY = r.top + window.scrollY + r.height / 2;
    return centerY >= yMin && centerY <= yMax;
  });

  const totalAvailable = scoped.length;
  const requestedTooHigh = totalAvailable > 0 && batchOffset >= totalAvailable;
  const safeOffset = requestedTooHigh ? 0 : Math.max(0, batchOffset);
  const picked = scoped.slice(safeOffset, safeOffset + maxControls);
  const omitted = Math.max(0, totalAvailable - (safeOffset + picked.length));

  const items = picked.map((el, idx) => {
    const rect = el.getBoundingClientRect();
    const tag = el.tagName.toLowerCase();
    const disabled = Boolean(el.disabled) || el.getAttribute("aria-disabled") === "true";
    return {
      id: idx + 1,
      role: getRole(el),
      name: getName(el),
      box: {
        x: Math.round(rect.left + window.scrollX),
        y: Math.round(rect.top + window.scrollY),
        w: Math.round(rect.width),
        h: Math.round(rect.height),
      },
      locator: buildLocator(el),
      disabled,
      tag,
      href: tag === "a" ? (el.getAttribute("href") || "") : null,
      input_type: tag === "input" ? ((el.getAttribute("type") || "text").toLowerCase()) : null,
    };
  });

  const hasPasswordInput = Array.from(document.querySelectorAll("input[type='password']")).some(isVisible);

  return {
    controls: items,
    omitted_controls: omitted,
    total_available_controls: totalAvailable,
    batch_offset: safeOffset,
    offset_reset: requestedTooHigh,
    has_more_controls: (safeOffset + picked.length) < totalAvailable,
    has_password_input: hasPasswordInput,
    page_title: document.title || "",
    viewport_width: window.innerWidth,
    viewport_height: window.innerHeight,
    page_height: scrollHeight,
  };
}
"""


def parse_collected_controls(raw: dict) -> tuple[list[Control], int, str, bool]:
    controls = [
        Control(
            id=int(item["id"]),
            role=str(item["role"]),
            name=str(item["name"]),
            box=Box(**item["box"]),
            locator=str(item["locator"]),
            disabled=bool(item.get("disabled", False)),
            tag=str(item.get("tag", "button")),
            href=item.get("href"),
            input_type=item.get("input_type"),
        )
        for item in raw.get("controls", [])[:MAX_CONTROLS]
    ]
    omitted = int(raw.get("omitted_controls", 0))
    title = str(raw.get("page_title", ""))
    has_password = bool(raw.get("has_password_input", False))
    return controls, omitted, title, has_password
