async function renderState() {
  const data = await chrome.storage.local.get([
    "enabled",
    "globalCount",
    "personalCount",
    "blockedDomains",
    "lastSync",
    "lastError"
  ]);

  const enabled = data.enabled !== undefined ? Boolean(data.enabled) : true;
  const globalCount = Number(data.globalCount || 0);
  const personalCount = Number(data.personalCount || 0);

  document.getElementById("status-val").textContent = enabled ? "Enabled" : "Disabled";
  document.getElementById("global-val").textContent = String(globalCount);
  document.getElementById("personal-val").textContent = String(personalCount);
  document.getElementById("sync-val").textContent = data.lastSync
    ? new Date(data.lastSync).toLocaleTimeString()
    : "Never";

  const errorBox = document.getElementById("error-box");
  if (data.lastError) {
    errorBox.textContent = `Native host: ${data.lastError}`;
    errorBox.style.display = "block";
  } else {
    errorBox.style.display = "none";
  }
}

document.getElementById("sync-btn").addEventListener("click", async () => {
  const btn = document.getElementById("sync-btn");
  btn.disabled = true;
  btn.textContent = "Syncing...";
  await chrome.runtime.sendMessage({ type: "sync_now" });
  await renderState();
  btn.disabled = false;
  btn.textContent = "Sync Settings Now";
});

renderState();
