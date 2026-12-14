/* Optional, consent-gated portfolio analytics. No visual UI on ordinary pages. */
(function () {
  "use strict";
  var HOST = "gmoon-code.github.io";
  var KEY = "moon-analytics-consent-v1";
  var SITE = "51dab636-96e9-4808-9cae-bd6e6f38c9d4";
  var VISITOR_KEY = "__insightflare_visitor_" + SITE + "__";
  var SRC = "https://website-analytics.gmoon-code.workers.dev/script.js?siteId=" + SITE;
  var publicPaths = new Set([
    "/", "/index.html", "/about.html", "/research.html", "/cv.html",
    "/projects.html", "/interests.html", "/contact.html", "/updates.html",
    "/teaching.html", "/research-action.html", "/research-scoping.html",
    "/pungmul.html", "/writing-biological-classification.html"
  ]);
  if (location.protocol !== "https:" || location.hostname !== HOST ||
      (!publicPaths.has(location.pathname) && !/^\/update-u\d+\.html$/i.test(location.pathname))) return;
  if (window.__moonAnalyticsConsentMounted) return;
  window.__moonAnalyticsConsentMounted = true;
  var loaded = false;

  function privacySignal() {
    var dnt = String(navigator.doNotTrack || "").trim().toLowerCase();
    return navigator.globalPrivacyControl === true || dnt === "1" || dnt === "yes";
  }
  function read() {
    try { return localStorage.getItem(KEY); } catch (e) { return null; }
  }
  function clearVisitor() {
    try { localStorage.removeItem(VISITOR_KEY); } catch (e) {}
  }
  function load() {
    if (loaded || window.__moonAnalyticsConsentDenied || privacySignal() || read() !== "accepted") return;
    loaded = true;
    var script = document.createElement("script");
    script.src = SRC;
    script.async = true;
    script.setAttribute("data-analytics-consent-key", KEY);
    script.referrerPolicy = "no-referrer";
    script.onerror = function () { loaded = false; script.remove(); };
    document.head.appendChild(script);
  }
  function mount() {
    // Ordinary portfolio pages are intentionally unchanged: no banner, popup,
    // panel, footer injection or automatic prompt.
    if (privacySignal() || read() !== "accepted") clearVisitor();
    window.addEventListener("storage", function (e) {
      if (e.key !== KEY && e.key !== null) return;
      if (read() !== "accepted" || privacySignal()) {
        window.__moonAnalyticsConsentDenied = true;
        clearVisitor();
        if (loaded) location.reload();
      } else if (!loaded) {
        window.__moonAnalyticsConsentDenied = false;
        load();
      }
    });
    load();
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", mount, {once:true});
  else mount();
})();
