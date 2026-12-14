/* Only used by the standalone privacy page. No tracker is loaded here. */
(function () {
  "use strict";
  if (location.protocol !== "https:" || location.hostname !== "gmoon-code.github.io" ||
      location.pathname !== "/privacy.html") return;
  var KEY = "moon-analytics-consent-v1";
  var VISITOR_KEY = "__insightflare_visitor_51dab636-96e9-4808-9cae-bd6e6f38c9d4__";
  var status = document.getElementById("analytics-status");
  var accept = document.getElementById("analytics-accept");
  var decline = document.getElementById("analytics-decline");
  if (!status || !accept || !decline) return;
  function privacySignal() {
    var dnt = String(navigator.doNotTrack || "").trim().toLowerCase();
    return navigator.globalPrivacyControl === true || dnt === "1" || dnt === "yes";
  }
  function read() {
    try { return localStorage.getItem(KEY); } catch (e) { return null; }
  }
  function refresh() {
    accept.disabled = privacySignal();
    status.textContent = privacySignal() ? "Analytics are disabled by your browser privacy preference." :
      read() === "accepted" ? "Analytics enabled for subsequent visits." : "Analytics disabled.";
  }
  accept.addEventListener("click", function () {
    if (privacySignal()) return;
    try {
      localStorage.setItem(KEY, "accepted");
      if (read() !== "accepted") throw Error("Could not save preference");
      refresh();
    } catch (e) {
      status.textContent = "Your browser could not save this preference.";
    }
  });
  decline.addEventListener("click", function () {
    try {
      localStorage.setItem(KEY, "declined");
      if (read() !== "declined") throw Error("Could not save preference");
      localStorage.removeItem(VISITOR_KEY);
      refresh();
    } catch (e) {
      try { localStorage.removeItem(KEY); localStorage.removeItem(VISITOR_KEY); } catch (ignored) {}
      status.textContent = "Your browser could not reliably save the preference. Clear this site's stored data to disable analytics.";
    }
  });
  window.addEventListener("storage", function (event) {
    if (event.key === KEY || event.key === null) refresh();
  });
  refresh();
})();
