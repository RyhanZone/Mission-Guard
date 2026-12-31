const HOST_NAME = "com.missionguard.host";
const SYNC_ALARM_NAME = "missionguard-config-sync";
const DOMAINS_PER_RULE = 500;

/**
 * Match a hostname against a Set of normalized domains (exact or subdomain).
 */
function findMatchingRule(hostname, domainSet) {
  const parts = hostname.toLowerCase().replace(/\.+$/, "").split(".");
  for (let i = 0; i < parts.length - 1; i++) {
    const candidate = parts.slice(i).join(".");
    if (domainSet.has(candidate)) {
      return candidate;
    }
  }
  return null;
}

/**
 * Update Chrome declarativeNetRequest dynamic rules using requestDomains batches
 * so both global and personal domains (plus subdomains) are blocked before load.
 */
async function updateBlockingRules(enabled, blockedDomains) {
  const existing = await chrome.declarativeNetRequest.getDynamicRules();
  const removeRuleIds = existing.map((r) => r.id);

  const addRules = [];
  if (enabled && Array.isArray(blockedDomains) && blockedDomains.length > 0) {
    for (let i = 0; i < blockedDomains.length; i += DOMAINS_PER_RULE) {
      const batch = blockedDomains.slice(i, i + DOMAINS_PER_RULE);
      addRules.push({
        id: Math.floor(i / DOMAINS_PER_RULE) + 1,
        priority: 1,
        action: {
          type: "redirect",
          redirect: { extensionPath: "/blocked.html" }
        },
        condition: {
          requestDomains: batch,
          resourceTypes: ["main_frame"]
        }
      });
    }
  }

  await chrome.declarativeNetRequest.updateDynamicRules({
    removeRuleIds,
    addRules
  });
  return addRules.length;
}

async function updateBadge(enabled, hasError) {
  if (hasError) {
    await chrome.action.setBadgeText({ text: "!" });
    await chrome.action.setBadgeBackgroundColor({ color: "#dc2626" });
    return;
  }
  await chrome.action.setBadgeText({ text: enabled ? "ON" : "OFF" });
  await chrome.action.setBadgeBackgroundColor({
    color: enabled ? "#dc2626" : "#64748b"
  });
}

async function reportSyncStatus(ok, error = "") {
  try {
    await chrome.runtime.sendNativeMessage(HOST_NAME, {
      type: "sync_status",
      ok,
      error
    });
  } catch {
    // Native host unreachable; already recorded in chrome.storage.local
  }
}

/**
 * Pull latest enabled flag, global_domains, and personal_domains from the local
 * Python app via Chrome Native Messaging.
 */
async function syncConfigFromHost() {
  try {
    const response = await chrome.runtime.sendNativeMessage(HOST_NAME, {
      type: "get_config"
    });
    if (!response || response.ok !== true) {
      throw new Error(response?.error || "Invalid response from native host");
    }

    const enabled = Boolean(response.enabled);
    const globalDomains = Array.isArray(response.global_domains)
      ? response.global_domains
      : [];
    const personalDomains = Array.isArray(response.personal_domains)
      ? response.personal_domains
      : [];
    const blockedDomains = Array.isArray(response.blocked_domains)
      ? response.blocked_domains
      : [...new Set([...globalDomains, ...personalDomains])];

    const ruleCount = await updateBlockingRules(enabled, blockedDomains);

    await chrome.storage.local.set({
      enabled,
      globalCount: globalDomains.length,
      personalCount: personalDomains.length,
      blockedDomains,
      ruleCount,
      lastSync: new Date().toISOString(),
      lastError: "",
      syncOk: true
    });

    await updateBadge(enabled, false);
    await reportSyncStatus(true);

    return {
      ok: true,
      enabled,
      globalCount: globalDomains.length,
      personalCount: personalDomains.length,
      blockedDomains
    };
  } catch (err) {
    const message = err?.message || String(err);
    const { enabled = true } = await chrome.storage.local.get("enabled");
    await chrome.storage.local.set({
      lastError: message,
      syncOk: false
    });
    await updateBadge(enabled, true);
    await reportSyncStatus(false, message);
    return { ok: false, error: message };
  }
}

async function ensureAlarm() {
  const existing = await chrome.alarms.get(SYNC_ALARM_NAME);
  if (!existing) {
    chrome.alarms.create(SYNC_ALARM_NAME, { periodInMinutes: 1 });
  }
}

chrome.runtime.onInstalled.addListener(async () => {
  await ensureAlarm();
  await syncConfigFromHost();
});

chrome.runtime.onStartup.addListener(async () => {
  await ensureAlarm();
  await syncConfigFromHost();
});

chrome.alarms.onAlarm.addListener(async (alarm) => {
  if (alarm.name === SYNC_ALARM_NAME) {
    await syncConfigFromHost();
  }
});

chrome.webNavigation.onBeforeNavigate.addListener(async (details) => {
  if (details.frameId !== 0) {
    return;
  }
  if (!details.url.startsWith("http://") && !details.url.startsWith("https://")) {
    return;
  }

  let hostname;
  try {
    hostname = new URL(details.url).hostname.toLowerCase();
  } catch {
    return;
  }

  const { enabled = true, blockedDomains = [] } = await chrome.storage.local.get([
    "enabled",
    "blockedDomains"
  ]);

  if (!enabled || !Array.isArray(blockedDomains) || blockedDomains.length === 0) {
    return;
  }

  const domainSet = new Set(blockedDomains.map((d) => String(d).toLowerCase()));
  const matchedRule = findMatchingRule(hostname, domainSet);
  if (!matchedRule) {
    return;
  }

  // Send only domain and matched rule — never full URL path, query, cookies, or form data.
  try {
    await chrome.runtime.sendNativeMessage(HOST_NAME, {
      type: "blocked_navigation",
      domain: hostname,
      matched_rule: matchedRule,
      timestamp: new Date().toISOString()
    });
    await chrome.storage.local.set({ lastError: "" });
  } catch (err) {
    const message = err?.message || String(err);
    await chrome.storage.local.set({ lastError: message });
    await updateBadge(enabled, true);
  }
});

chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  (async () => {
    if (message?.type === "sync_now") {
      const result = await syncConfigFromHost();
      sendResponse(result);
      return;
    }
    if (message?.type === "close_current_tab" && sender.tab?.id) {
      await chrome.tabs.remove(sender.tab.id);
      sendResponse({ ok: true });
      return;
    }
    sendResponse({ ok: false, error: "Unknown message type" });
  })();
  return true;
});
