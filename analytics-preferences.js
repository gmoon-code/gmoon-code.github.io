/* Standalone privacy preferences; never loads a tracker. */
(function () {
  "use strict";
  if (location.protocol !== "https:" || location.hostname !== "gmoon-code.github.io" || location.pathname !== "/privacy.html") return;
  var KEY = "moon-analytics-consent-v1";
  var VISITOR = "__insightflare_visitor_51dab636-96e9-4808-9cae-bd6e6f38c9d4__";
  var status = document.getElementById("analytics-status");
  var basic = document.getElementById("analytics-basic");
  var accept = document.getElementById("analytics-accept");
  var decline = document.getElementById("analytics-decline");
  if (!status || !basic || !accept || !decline) return;
  function blocked() {
    return navigator.globalPrivacyControl === true || /^(1|yes)$/i.test(String(navigator.doNotTrack || "").trim());
  }
  function refresh() {
    basic.disabled = accept.disabled = blocked();
    try {
      var choice = localStorage.getItem(KEY);
      status.textContent = blocked() ? "Analytics are disabled by your browser privacy preference." : choice === "declined" ? "All analytics disabled." : choice === "accepted" ? "Basic and detailed analytics enabled." : "Basic statistics only; detailed analytics disabled.";
    } catch (e) { status.textContent = "Browser storage is unavailable; analytics remain disabled."; }
  }
  function choose(choice) {
    if (choice !== "declined" && blocked()) return;
    try {
      localStorage.setItem(KEY, choice);
      if (localStorage.getItem(KEY) !== choice) throw Error("Preference not saved");
      if (choice !== "accepted") localStorage.removeItem(VISITOR);
      refresh();
    } catch (e) {
      status.textContent = "Your browser could not reliably save this preference. To stop all analytics, enable Do Not Track or Global Privacy Control in your browser, or block the analytics service. Clearing site data removes your saved preference and restores the basic default.";
    }
  }
  basic.addEventListener("click", function () { choose("basic"); });
  accept.addEventListener("click", function () { choose("accepted"); });
  decline.addEventListener("click", function () { choose("declined"); });
  window.addEventListener("storage", function (e) { if (e.key === KEY || e.key === null) refresh(); });
  refresh();
})();
