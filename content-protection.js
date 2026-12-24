/* Casual-copy deterrence, not access control. No network or storage access. */
(function () {
  "use strict";

  // Central rollback switch: false makes every included page fail open.
  const MASTER_ENABLED = true;
  const documentRoot = document.documentElement;
  const PAGE_OPT_IN = "data-moon-content-protection";
  const ACTIVE = "data-moon-content-protection-active";
  const OPT_IN = '[data-moon-protect="text"]';
  const UNIT = "data-moon-protection-unit";
  const ACTIVE_UNIT = '[' + UNIT + '="active"]';

  // Only individual prose elements may opt in, never whole article shells.
  const TEXT_UNIT = "p, span, li";
  const EXEMPT = [
    "a", "button", "input", "textarea", "select", "option", "label", "form",
    "nav", "header", "footer", "aside", "details", "summary",
    "table", "figure", "figcaption", "blockquote", "pre", "code", "kbd", "samp",
    "iframe", "canvas", "svg", "video", "audio",
    "[contenteditable]", "[data-moon-protection-exempt]",
    '[role="textbox"]', '[role="button"]', '[role="link"]',
    '[role="combobox"]', '[role="checkbox"]', '[role="radio"]',
    '[role="slider"]', '[role="switch"]', '[role="menuitem"]',
    '[role="tab"]', '[role="listbox"]', '[role="option"]'
  ].join(",");
  const INTERACTIVE_DESCENDANT = EXEMPT + ",[tabindex]";
  const EDITABLE = "input,textarea,select,[contenteditable],[role='textbox']";

  const excludedPath = /(?:^|\/)(?:editor(?:-v2)?\.html|editors\.html|fluid-layout-lab\.html|studio(?:\/|$)|editor-v2-previews(?:\/|$)|connection-studio(?:\/|$))/i;

  // Embedded editor previews must remain editable, even with opt-in HTML.
  function permittedPage() {
    return MASTER_ENABLED &&
      window.self === window.top &&
      !excludedPath.test(window.location.pathname) &&
      documentRoot.getAttribute(PAGE_OPT_IN) === "on";
  }

  function eligible(unit) {
    return unit.matches(TEXT_UNIT) &&
      unit.matches(OPT_IN) &&
      !!unit.closest("main") &&
      !unit.closest(EXEMPT) &&
      !unit.isContentEditable &&
      !unit.matches("[tabindex]") &&
      !unit.querySelector(INTERACTIVE_DESCENDANT) &&
      !unit.querySelector(OPT_IN) &&
      !!unit.textContent.trim();
  }

  function deactivate() {
    documentRoot.removeAttribute(ACTIVE);
    document.querySelectorAll(ACTIVE_UNIT).forEach(function (unit) {
      unit.removeAttribute(UNIT);
    });
  }

  function refresh() {
    if (!permittedPage()) {
      deactivate();
      return;
    }
    document.querySelectorAll(ACTIVE_UNIT).forEach(function (unit) {
      if (!eligible(unit)) unit.removeAttribute(UNIT);
    });
    document.querySelectorAll("main " + OPT_IN).forEach(function (unit) {
      if (eligible(unit)) unit.setAttribute(UNIT, "active");
    });
    documentRoot.setAttribute(ACTIVE, "true");
  }

  // A selection can span several elements. Check its actual text nodes, not
  // event.target or the selection's common ancestor alone.
  function rangeIncludesUnit(range, unit) {
    if (range.collapsed || !range.intersectsNode(unit)) return false;
    // Filtered/paginated feed entries remain active in the DOM. A range may
    // cross them without selecting any rendered prose. Ignore only entries
    // that are explicitly hidden AND actually display:none at copy time.
    // A shown entry (including a CSS override of [hidden]) stays protected.
    const hiddenFeedEntry = unit.closest(".feed > article[hidden]");
    if (hiddenFeedEntry && getComputedStyle(hiddenFeedEntry).display === "none") return false;
    const walker = document.createTreeWalker(unit, NodeFilter.SHOW_TEXT);
    let node;
    while ((node = walker.nextNode())) {
      if (!node.data.trim() || !range.intersectsNode(node)) continue;
      const start = range.startContainer === node ? range.startOffset : 0;
      const end = range.endContainer === node ? range.endOffset : node.length;
      if (end > start && node.data.slice(start, end).trim()) return true;
    }
    return false;
  }

  function isEditable(node) {
    return node instanceof Element &&
      (node.isContentEditable || !!node.closest(EDITABLE));
  }

  function onCopy(event) {
    if (event.defaultPrevented || !permittedPage() ||
        documentRoot.getAttribute(ACTIVE) !== "true" ||
        isEditable(event.target) || isEditable(document.activeElement)) return;

    const selection = window.getSelection();
    if (!selection || selection.isCollapsed || !selection.rangeCount) return;
    const units = Array.from(document.querySelectorAll(ACTIVE_UNIT)).filter(eligible);
    for (let index = 0; index < selection.rangeCount; index++) {
      const range = selection.getRangeAt(index);
      if (units.some(function (unit) { return rangeIncludesUnit(range, unit); })) {
        // Do not overwrite, inspect or transmit the clipboard.
        event.preventDefault();
        return;
      }
    }
  }

  function start() {
    // Remove any stale runtime markers from static or editor-exported markup.
    deactivate();
    if (!permittedPage()) return;
    refresh();
    document.addEventListener("copy", onCopy);
    // Static pages normally never need a refresh. This keeps an opted-in
    // page fail-open if a text unit later gains an interactive child or
    // if the page/element's explicit opt-in is removed.
    const observer = new MutationObserver(refresh);
    observer.observe(documentRoot, {
      childList: true,
      subtree: true,
      attributes: true,
      attributeFilter: [
        PAGE_OPT_IN, "data-moon-protect", "data-moon-protection-exempt",
        "contenteditable", "role", "tabindex"
      ]
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", start, { once: true });
  } else {
    start();
  }
})();
