(() => {
  const script = document.currentScript;
  const websiteId = script?.dataset.websiteId;
  if (!websiteId) return;

  // Avoid installing two sets of listeners for the same website.
  const installed = (window.__pulseTrackSites ??= new Set());
  if (installed.has(websiteId)) return;
  installed.add(websiteId);

  const collectorUrl = new URL("/api/v1/collect", script.src);
  const storageKey = `pulsetrack:${websiteId}:visit`;
  const sessionTimeout = 30 * 60 * 1000;
  let memoryVisit = null;

  function entrySource() {
    if (!document.referrer) return null;
    try {
      const host = new URL(document.referrer).hostname;
      return host && host !== location.hostname ? host : null;
    } catch {
      return null;
    }
  }

  function updateVisit(now) {
    let previous = memoryVisit;
    try {
      const stored = localStorage.getItem(storageKey);
      if (stored) previous = JSON.parse(stored);
    } catch {
      // The page can still collect events using in-memory state.
    }

    const continuing =
      previous?.sessionId &&
      now >= previous.lastActivity &&
      now - previous.lastActivity < sessionTimeout;

    const visit = {
      visitorId: previous?.visitorId || crypto.randomUUID(),
      sessionId: continuing ? previous.sessionId : crypto.randomUUID(),
      referrerHost: continuing ? previous.referrerHost : entrySource(),
      lastActivity: now,
    };

    memoryVisit = visit;
    try {
      localStorage.setItem(storageKey, JSON.stringify(visit));
    } catch {
      // Storage may be unavailable in this browser.
    }
    return visit;
  }

  async function makeEvent(eventName, pagePath) {
    const now = Date.now();
    const visit = navigator.locks
      ? await navigator.locks.request(storageKey, () => updateVisit(now))
      : updateVisit(now);

    return {
      website_public_id: websiteId,
      event_id: crypto.randomUUID(),
      event_name: eventName,
      page_path: pagePath,
      occurred_at: new Date(now).toISOString(),
      visitor_id: visit.visitorId,
      session_id: visit.sessionId,
      referrer_host: visit.referrerHost,
    };
  }

  function postEvent(payload) {
    return fetch(collectorUrl, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      credentials: "omit",
      keepalive: true,
      body: JSON.stringify(payload),
    });
  }

  function isActive() {
    return document.visibilityState === "visible" && document.hasFocus();
  }

  function beginPage() {
    const path = location.pathname;
    const payload = makeEvent("page_view", path);
    void payload.then(postEvent).catch(() => {});

    return {
      path,
      payload,
      elapsed: 0,
      activeSince: isActive() ? performance.now() : null,
    };
  }

  let page = beginPage();

  function checkpoint(continueTiming) {
    const now = performance.now();

    if (page.activeSince !== null) {
      page.elapsed += now - page.activeSince;
    }

    page.activeSince = continueTiming && isActive() ? now : null;

    // Capture this page and this duration before navigation can change them.
    const payload = page.payload;
    const activeMs = Math.floor(page.elapsed);
    void payload
      .then((event) => postEvent({ ...event, active_ms: activeMs }))
      .catch(() => {});
  }

  function resumeTiming() {
    if (page.activeSince === null && isActive()) {
      page.activeSince = performance.now();
    }
  }

  window.addEventListener("focus", resumeTiming);
  window.addEventListener("blur", () => checkpoint(false));
  window.addEventListener("pagehide", () => checkpoint(false));
  window.addEventListener("pageshow", resumeTiming);

  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "hidden") {
      checkpoint(false);
    } else {
      resumeTiming();
    }
  });

  // Save partial progress on long visits, even before the visitor leaves.
  window.setInterval(() => {
    if (page.activeSince !== null) checkpoint(true);
  }, 15000);

  function trackNavigation() {
    if (location.pathname === page.path) return;
    checkpoint(false);
    page = beginPage();
  }

  for (const method of ["pushState", "replaceState"]) {
    const original = history[method];
    history[method] = function (...args) {
      const result = original.apply(this, args);
      trackNavigation();
      return result;
    };
  }

  window.addEventListener("popstate", trackNavigation);

  document.addEventListener(
    "click",
    (event) => {
      if (!(event.target instanceof Element)) return;

      const element = event.target.closest("[data-pulsetrack-click]");
      const label = element?.dataset.pulsetrackClick;
      if (label && /^[a-z][a-z0-9_]{0,57}$/.test(label)) {
        void makeEvent(`click_${label}`, location.pathname)
          .then(postEvent)
          .catch(() => {});
      }
    },
    true
  );

  window.addEventListener("pulsetrack:track", (event) => {
    const label = event.detail?.name;
    if (typeof label !== "string" || !/^[a-z][a-z0-9_]{0,56}$/.test(label)) {
      return;
    }

    void makeEvent(`custom_${label}`, location.pathname)
      .then(postEvent)
      .catch(() => {});
  });
})();
