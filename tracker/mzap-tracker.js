/*!
 * MZAPDataAnalytics Cookieless Web Tracker (< 2 KB)
 * Zero cookies, zero localStorage, zero IP logging, zero personal data.
 * Usage:
 *   <script defer src="/mzap-tracker.js"
 *           data-project="edouard-camians"
 *           data-endpoint="https://analytics-api.mzapdata.com/api/collect"></script>
 */
(function (win, doc) {
  "use strict";

  var script = doc.currentScript;
  if (!script) return;

  var projectId = script.getAttribute("data-project");
  var endpoint = script.getAttribute("data-endpoint");
  if (!projectId || !endpoint) return;

  if (script.getAttribute("data-respect-dnt") === "true" && (win.doNotTrack === "1" || navigator.doNotTrack === "1")) {
    return;
  }

  function detectDevice() {
    var ua = (navigator.userAgent || "").toLowerCase();
    if (/ipad|tablet|playbook|silk|(android(?!.*mobi))/i.test(ua)) return "tablet";
    if (/mobi|iphone|ipod|android|blackberry|opera mini|iemobile/i.test(ua)) return "mobile";
    return "desktop";
  }

  function extractReferrerHost() {
    if (!doc.referrer) return null;
    try {
      var refUrl = new URL(doc.referrer);
      if (refUrl.hostname === win.location.hostname) return null;
      return refUrl.hostname.toLowerCase();
    } catch (e) {
      return null;
    }
  }

  var lastSentPath = null;

  function sendPageview() {
    var path = (win.location.pathname || "/").slice(0, 512);
    if (path === lastSentPath) return;
    lastSentPath = path;

    var params = new URLSearchParams(win.location.search || "");
    var payload = JSON.stringify({
      project_id: projectId,
      path: path,
      referrer_host: extractReferrerHost(),
      utm_source: params.get("utm_source") || null,
      utm_medium: params.get("utm_medium") || null,
      utm_campaign: params.get("utm_campaign") || null,
      device_type: detectDevice()
    });

    try {
      if (navigator.sendBeacon) {
        var blob = new Blob([payload], { type: "application/json" });
        if (navigator.sendBeacon(endpoint, blob)) return;
      }
    } catch (e) {}

    try {
      fetch(endpoint, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: payload,
        keepalive: true,
        credentials: "omit"
      }).catch(function () {});
    } catch (e) {}
  }

  // SPA navigace (React / Vite / Next.js pushState + popstate)
  if (win.history && win.history.pushState) {
    var origPush = win.history.pushState;
    win.history.pushState = function () {
      var res = origPush.apply(this, arguments);
      setTimeout(sendPageview, 0);
      return res;
    };
    win.addEventListener("popstate", sendPageview);
  }

  if (doc.readyState === "complete" || doc.readyState === "interactive") {
    sendPageview();
  } else {
    doc.addEventListener("DOMContentLoaded", sendPageview, { once: true });
  }
})(window, document);
