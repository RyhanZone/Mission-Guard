const HOST_NAME = "com.missionguard.host";
const SYNC_ALARM_NAME = "missionguard-config-sync";

/**
 * Check if a hostname matches a configured domain rule (exact or subdomain).
 */
function findMatchingRule(hostname, blockedDomains) {
  const host = hostname.toLowerCase();
  for (const rule of blockedDomains) {
    const d = rule.toLowerCase();
    if (host === d || host.endsWith("." + d)) {
      return d;
    }
  }
  return null;
}

/**
 * Update Chrome declarativeNetRequest dynamic rules to block matching main-frame
 * navigations before the destination page loads.
 */
async function updateBlockingRules(enabled, blockedDomains) {
  const existing = await chrome.declarativeNetRequest.getDynamicRules();
  const removeRuleIds = existing.map((r) => r.id);

  const addRules = [];
  if (enabled && Array.isArray(blockedDomains)) {
    blockedDomains.forEach((domain, index) => {
      addRules.push({
        id: index + 1,
        priority: 1,
        action: {
          type: "redirect",
          redirect: { extensionPath: "/blocked.html" }
        },
        condition: {
          urlFilter: `||${domain}^`,
          resourceTypes: ["main_frame"]
        }
      });
    });
  }

  await chrome.declarativeNetRequest.updateDynamicRules({
    removeRuleIds,
    addRules
  });
}

async function updateBadge(enabled, hasError) {
  if (hasError) {
    await chrome.action.setBadgeText({ text: "!" });
    await chrome.action.setBadgeBackgroundColor({ color: "#dc2626" });
    return;
  }
  await chrome.action.setBadgeText({ text: enabled ? "ON" : "OFF" });
  await chrome.action.setBadgeBackgroundColor({
    color: enabled ? "#2563eb" : "#64748b"
  });
}

/**
 * Pull latest enabled flag and blocked_domains from the local Python app
 * via Chrome Native Messaging.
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
    const blockedDomains = Array.isArray(response.blocked_domains)
      ? response.blocked_domains
      : [];

    await chrome.storage.local.set({
      enabled,
      blockedDomains,
      lastSync: new Date().toISOString(),
      lastError: ""
    });

    await updateBlockingRules(enabled, blockedDomains);
    await updateBadge(enabled, false);

    return { ok: true, enabled, blockedDomains };
  } catch (err) {
    const message = err?.message || String(err);
    const { enabled = true } = await chrome.storage.local.get("enabled");
    await chrome.storage.local.set({ lastError: message });
    await updateBadge(enabled, true);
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

  const matchedRule = findMatchingRule(hostname, blockedDomains);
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
