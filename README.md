# MissionGuard — Windows Desktop Focus Interruption App

MissionGuard is a local-first Windows desktop application built with **Python**, **PySide6**, **Qt Multimedia**, and a **Chrome Manifest V3 Extension** connected via **Chrome Native Messaging**.

When you attempt to visit a website matching your locally configured blocked-domain list in Google Chrome, MissionGuard immediately blocks the navigation before the destination page loads and launches a full-screen motivational MP4 video.

---

## Architecture

```text
[Google Chrome (MV3 Extension)]
  ├── declarativeNetRequest: redirects blocked main-frame navigation -> /blocked.html (before page loads)
  ├── webNavigation.onBeforeNavigate: detects blocked domain (main frame only)
  └── chrome.runtime.sendNativeMessage("com.missionguard.host", ...)
            │
            ▼ (4-byte length-prefixed JSON over stdin/stdout)
[Native Messaging Host: native_host/native_host.py]
  ├── get_config: reads %LOCALAPPDATA%\MissionGuard\settings.json
  └── blocked_navigation: forwards event to \\.\pipe\MissionGuardIPC
            │             (auto-launches MissionGuard in background if closed)
            ▼ (Windows Named Pipe via QLocalServer)
[MissionGuard Desktop App: missionguard/app.py]
  ├── FocusVideoWindow (PySide6 + Qt Multimedia): full-screen MP4 player + "Return to Previous Task"
  ├── SettingsWindow: video selection, blocked domains, enable/disable, test playback, startup, logs
  ├── MissionGuardTray: keeps app running in Windows system tray when closed
  └── SQLite DiagnosticLogger: %LOCALAPPDATA%\MissionGuard\missionguard.db
```

---

## Project Structure

- `missionguard/app.py` — Main entry point, single-instance guard, tray & IPC wiring.
- `missionguard/config.py` — Local `settings.json`, domain normalization, and SQLite `DiagnosticLogger`.
- `missionguard/video_player.py` — Full-screen `QMediaPlayer` + `QVideoWidget` overlay with duplicate/cooldown protection and error fallback.
- `missionguard/settings_window.py` — Minimal Settings Window (6 requested controls only).
- `missionguard/ipc.py` — `QLocalServer` named-pipe server and pure-Python client.
- `missionguard/startup.py` — `HKCU\Software\Microsoft\Windows\CurrentVersion\Run` Windows startup integration.
- `missionguard/tray.py` — Windows system tray icon and context menu.
- `extension/` — Chrome Extension (Manifest V3): `manifest.json`, `background.js`, `blocked.html`, `popup.html`.
- `native_host/` — `native_host.py` and `register_host.py` for Chrome Native Messaging.
- `packaging/build_exe.ps1` — Optional PyInstaller build script.
- `tests/` — Automated pytest suite for all phases.

---

## Setup Instructions

### 1. Python Environment

```powershell
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
```

### 2. Launch MissionGuard & Configure Settings

```powershell
.\.venv\Scripts\python.exe -m missionguard.app
```

In the Settings Window:
1. Click **Select Video...** and choose a local `.mp4` motivational video.
2. Add one or more domains under **Blocked Domains** (e.g., `example.com`).
3. Click **Test Video Playback** to verify full-screen playback and the **Return to Previous Task** button.
4. Close the Settings Window — MissionGuard stays running in the Windows system tray.

### 3. Install the Chrome Extension (Unpacked)

1. Open Google Chrome and navigate to `chrome://extensions`.
2. Enable **Developer mode** (top-right toggle).
3. Click **Load unpacked** and select the `extension` folder inside this repository.
4. Copy the 32-character **Extension ID** shown on the MissionGuard card.

### 4. Register Chrome Native Messaging

Run the registration script with your Extension ID:

```powershell
.\.venv\Scripts\python.exe native_host\register_host.py <YOUR_32_CHAR_EXTENSION_ID>
```

This creates:
- `native_host/native_host_launcher.bat`
- `native_host/com.missionguard.host.json`
- Registry key `HKCU\Software\Google\Chrome\NativeMessagingHosts\com.missionguard.host`

Then open the MissionGuard extension popup in Chrome and click **Sync Settings Now**.

---

## Testing Steps

### Automated Tests

```powershell
.\.venv\Scripts\pytest.exe -v
```

### Manual End-to-End Verification

1. **Test Playback**: Open Settings -> click **Test Video Playback**. Confirm full-screen playback and click **Return to Previous Task** when finished.
2. **Test Chrome Blocking**: With MissionGuard running (or even closed — Native Messaging will auto-start it), navigate to a blocked domain (e.g. `https://example.com`) in Chrome.
   - Chrome should immediately redirect the tab to MissionGuard's local `blocked.html` before the destination page loads.
   - MissionGuard should open the full-screen motivational video.
3. **Test Duplicate Prevention**: Rapidly open two tabs to a blocked domain. Only one video window should appear (the second is logged as `interruption_debounced`).
4. **Test Missing Video Handling**: Temporarily rename or clear the video path, then click **Test Video Playback**. MissionGuard should display a clear full-screen fallback message with **Return to Previous Task** and **Open Settings** buttons.
5. **Test System Tray & Startup**: Close the Settings window and verify the MissionGuard icon remains in the Windows system tray. Toggle **Start with Windows** and verify `HKCU\Software\Microsoft\Windows\CurrentVersion\Run\MissionGuard`.

---

## Privacy & Reliability

- **100% Local**: No telemetry, no cloud sync, no external servers.
- **Minimal Data**: The Chrome extension only sends the matched hostname (`domain` and `matched_rule`) to the local Native Messaging host — never full URL paths, query strings, cookies, passwords, or form contents.
- **Non-Destructive**: Never terminates the Chrome process or unrelated applications.

---

## Limitations of Domain-Based Detection

1. **Google Chrome Only**: This extension runs in Google Chrome (and Chromium browsers where the same Native Messaging registry key is configured). Other browsers (Firefox, Edge without registration) are not intercepted.
2. **Incognito Mode**: Chrome disables extensions in Incognito windows by default unless you explicitly enable **"Allow in Incognito"** in `chrome://extensions` -> MissionGuard -> **Details**.
3. **Domain Rules Only**: Detection matches explicit hostnames and their subdomains (e.g., `example.com` matches `example.com` and `www.example.com`). Direct IP addresses, non-HTTP protocols, or desktop apps outside Chrome are not matched.
4. **Redirect / Cache**: Previously cached service workers on a site may occasionally respond before `webNavigation` fires; `declarativeNetRequest` blocks the main-frame network request before loading.

---

## Troubleshooting

- **Extension popup shows `Native host: Specified native messaging host not found`**:
  - Re-run `.\.venv\Scripts\python.exe native_host\register_host.py <EXTENSION_ID>` and restart Chrome.
- **Extension popup shows `Access to the specified native messaging host is forbidden`**:
  - The Extension ID in `native_host/com.missionguard.host.json` does not match the ID in `chrome://extensions`. Re-run `register_host.py` with the exact ID.
- **Video window opens but shows a codec or playback error**:
  - Ensure the file is a standard H.264/AAC `.mp4` supported by Windows Media Foundation / Qt Multimedia.
- **Settings changes don't take effect in Chrome immediately**:
  - The extension syncs automatically every 1 minute and on Chrome startup. Open the MissionGuard extension popup and click **Sync Settings Now** to sync immediately.
