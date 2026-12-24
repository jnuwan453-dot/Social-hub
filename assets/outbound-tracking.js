/* Global Social Hub — GA4 outbound click tracking.
   Delegated listener: any external http(s) link click sends an
   outbound_click event. Never blocks or delays navigation. */
(function () {
  "use strict";
  if (window.__gshOutboundLoaded) return;
  window.__gshOutboundLoaded = true;
  document.addEventListener("click", function (e) {
    if (!e.target.closest || typeof window.gtag !== "function") return;
    var link = e.target.closest('a[href^="http"]');
    if (!link || link.hostname === window.location.hostname) return;
    window.gtag("event", "outbound_click", {
      link_url: link.href,
      link_domain: link.hostname,
      link_text: (link.textContent || "").replace(/\s+/g, " ").trim().slice(0, 100),
      page_location: window.location.href
    });
  });
})();
