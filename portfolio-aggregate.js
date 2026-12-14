/* Aggregate-only page measurement; honours opt-out and browser privacy signals. */
(function () {
  "use strict";
  if (location.protocol !== "https:" || location.hostname !== "gmoon-code.github.io") return;
  var p = location.pathname === "/index.html" ? "/" : location.pathname;
  var pages = ["/","/research.html","/cv.html","/projects.html","/interests.html","/contact.html","/updates.html","/teaching.html","/research-action.html","/research-scoping.html","/pungmul.html","/writing-biological-classification.html"];
  if (pages.indexOf(p) === -1 && !/^\/update-u[0-9]{2,6}\.html$/.test(p)) return;
  if (navigator.globalPrivacyControl === true || /^(1|yes)$/i.test(String(navigator.doNotTrack || "").trim())) return;
  try {
    var preference = localStorage.getItem("moon-analytics-consent-v1");
    if (preference !== null && preference !== "basic" && preference !== "accepted") return;
  } catch (e) { return; }
  if (window.__moonAggregateCounted || document.visibilityState === "prerender") return;
  window.__moonAggregateCounted = true;
  fetch("https://website-analytics.gmoon-code.workers.dev/portfolio-aggregate", {
    method: "POST",
    mode: "cors",
    credentials: "omit",
    referrerPolicy: "no-referrer",
    headers: {"Content-Type":"text/plain"},
    body: p,
    keepalive: true,
    cache: "no-store"
  }).catch(function () {});
})();
