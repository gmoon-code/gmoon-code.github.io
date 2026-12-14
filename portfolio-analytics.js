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
  /* Fixed event names only; never attach link URLs, text, form values or identifiers. */
  function mountEngagement() {
    if (window.__moonEngagementMounted) return;
    window.__moonEngagementMounted = true;
    var article = /^\/update-u[0-9]{2,6}\.html$/.test(location.pathname)
      ? document.querySelector("article.reading") : null;
    var ownWorks = ["/10.35542/osf.io/kznvj_v1", "/10.35542/osf.io/4nj9r"];
    var sentScroll = new Set();
    var count = 0;
    function emit(name) {
      if (window.__moonAnalyticsConsentDenied || privacySignal() || read() !== "accepted" ||
          count >= 30 || !window.insightflare || typeof window.insightflare.track !== "function") return false;
      try {
        window.insightflare.track(name);
        count++;
        return true;
      } catch (e) { return false; }
    }
    function handleClick(event) {
      if (event.isTrusted !== true || (event.type === "auxclick" && event.button !== 1)) return;
      var target = event.target;
      if (!target || typeof target.closest !== "function") return;
      if (location.pathname === "/cv.html" && target.closest("button.resume-print")) {
        emit("cv_print_pdf_click");
        return;
      }
      var link = target.closest("a[href]");
      if (!link) return;
      var url;
      try { url = new URL(link.href, location.href); } catch (e) { return; }
      if (url.protocol !== "https:" && url.protocol !== "http:") return;
      var doi = /^(doi\.org|dx\.doi\.org)$/.test(url.hostname.toLowerCase());
      var doiPath = url.pathname.toLowerCase().replace(/\/$/, "");
      if (doi && ownWorks.indexOf(doiPath) !== -1) {
        emit("publication_link_click");
      } else if (doi && (location.pathname === "/research.html" || location.pathname === "/cv.html" || (article && article.contains(link)))) {
        emit("reference_doi_click");
      } else if (article && article.contains(link) && url.origin !== location.origin) {
        emit("article_source_link_click");
      }
    }
    document.addEventListener("click", handleClick, true);
    document.addEventListener("auxclick", handleClick, true);
    if (article) {
      var initialScroll = window.scrollY || 0;
      var previousScroll = initialScroll;
      function scrollProgress() {
        var y = window.scrollY || 0;
        var downward = y > previousScroll;
        previousScroll = y;
        if (!downward || y < initialScroll + 24 || document.visibilityState !== "visible") return;
        var rect = article.getBoundingClientRect();
        var viewport = window.innerHeight || document.documentElement.clientHeight;
        if (rect.height <= viewport || rect.height <= 0) return;
        var depth = Math.max(0, Math.min(1, (viewport - rect.top) / rect.height));
        [50, 90].forEach(function (pct) {
          if (depth >= pct / 100 && !sentScroll.has(pct) && emit("article_scroll_" + pct)) sentScroll.add(pct);
        });
      }
      window.addEventListener("scroll", scrollProgress, {passive:true});
    }
  }
  function load() {
    if (loaded || window.__moonAnalyticsConsentDenied || privacySignal() || read() !== "accepted") return;
    loaded = true;
    var script = document.createElement("script");
    script.src = SRC;
    script.async = true;
    script.setAttribute("data-analytics-consent-key", KEY);
    script.referrerPolicy = "no-referrer";
    script.onload = mountEngagement;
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
