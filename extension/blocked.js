document.getElementById("close-tab-btn").addEventListener("click", async () => {
  try {
    await chrome.runtime.sendMessage({ type: "close_current_tab" });
  } catch {
    window.close();
  }
});
