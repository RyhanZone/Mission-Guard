# MissionGuard — Windows Desktop Focus Interruption App

MissionGuard is a local-first Windows desktop application built with **Python**, **PySide6**, **Qt Multimedia**, and a **Chrome Manifest V3 Extension** connected via **Chrome Native Messaging**.

When you attempt to visit a website matching the built-in **Global Blocklist** or your **Personal Blocklist** in Google Chrome, MissionGuard immediately blocks the navigation before the destination page loads and launches a full-screen motivational MP4 video, followed by a **"Return to Previous Task"** button.

---

## Architecture

```text
[Google Chrome (MV3 Extension: extension/)]
  ├── declarativeNetRequest (requestDomains batches): redirects blocked main-frame navigation -> /blocked.html before load
  ├── webNavigation.onBeforeNavigate: detects blocked hostname (main frame only, fast Set lookup)
  └── chrome.runtime.sendNativeMessage("com.missionguard.host", ...)
            │  (4-byte length-prefixed JSON over stdin/stdout)
            ▼
[Native Messaging Host: native_host/native_host.py or MissionGuard.exe --native-host]
  ├── get_config: merges Global Blocklist + Personal Blocklist and records sync_status.json
  └── blocked_navigation: forwards event to \\.\pipe\MissionGuardIPC
            │             (auto-launches MissionGuard in background if closed)
            ▼  (Windows Named Pipe via QLocalServer)
[MissionGuard Desktop App: missionguard/app.py]
  ├── FocusVideoWindow: full-screen MP4 player + deferred EndOfMedia -> "Return to Previous Task"
  ├── SettingsWindow: 7-page anime-inspired dark UI (Dashboard, Protection, Global/Personal Blocklists, Video, App Settings, Diagnostics)
  ├── MissionGuardTray: keeps app running in Windows system tray when closed
  └── SQLite DiagnosticLogger: %LOCALAPPDATA%\MissionGuard\missionguard.db
```

---

## Global vs. Personal Blocklist

- **Built-in Global Blocklist** (`missionguard/data/global_blocklist.json`):
  - **Source**: Curated subset derived from StevenBlack Unified Hosts (`porn` extension) & public adult-domain blocklists (`https://github.com/StevenBlack/hosts`).
  - **License**: `MIT` | **Updated**: `2026-12-31`.
  - **Coverage**: Provides broad baseline coverage of major adult websites, but no blocklist can guarantee coverage of every adult website on the internet.
  - **Protection**: Read-only in the UI. Individual global entries cannot be edited or removed from the normal interface. Developers/administrators can update it via `scripts/update_global_blocklist.py` without touching personal entries.
- **Personal Blocklist** (`%LOCALAPPDATA%\MissionGuard\settings.json`):
  - Stored separately from the built-in dataset.
  - Users can add, search/filter, and remove personal domains. Removing a personal entry never removes a matching protected global entry.

---

## Setup & Installation

### Option A: Windows Installer (Recommended for Everyday Use)

1. Run `MissionGuard-Setup.exe` (built into `dist\installer\MissionGuard-Setup.exe`).
2. Launch **MissionGuard** from the Start Menu or Desktop shortcut.
3. Load the Chrome Extension:
   - Open `chrome://extensions` in Google Chrome and enable **Developer mode**.
   - Click **Load unpacked** and select the `extension` folder (inside the install directory `_internal\extension`, or the repo's `extension` folder).
   - Copy the 32-character **Extension ID**.
4. In MissionGuard, go to **Application Settings -> Chrome Native Messaging Registration**, paste the Extension ID, and click **Register Native Host**.
5. Click the MissionGuard icon in Chrome -> **Sync Settings Now**.

### Option B: Run from Source (Development)

```powershell
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
.\.venv\Scripts\python.exe -m missionguard.app
```

Register Native Messaging from CLI if preferred:

```powershell
.\.venv\Scripts\python.exe native_host\register_host.py <YOUR_32_CHAR_EXTENSION_ID>
```

---

## Building Standalone Executable & Installer

### 1. Build `MissionGuard.exe`

```powershell
powershell -ExecutionPolicy Bypass -File .\packaging\build_exe.ps1
```

Output: `dist\MissionGuard\MissionGuard.exe`

### 2. Build `MissionGuard-Setup.exe` (Requires Inno Setup 6)

```powershell
& "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" .\packaging\MissionGuard.iss
```

Output: `dist\installer\MissionGuard-Setup.exe`

---

## Privacy & Limitations

- **100% Local**: Settings (`settings.json`), sync state (`sync_status.json`), and diagnostic logs (`missionguard.db`) are stored locally in `%LOCALAPPDATA%\MissionGuard\` and preserved across upgrades.
- **Minimal Data**: Chrome only sends the matched hostname (`domain` and `matched_rule`) — never full URL paths, query strings, cookies, passwords, or form contents.
- **Limitations**:
  - Applies only to Google Chrome (and requires **Allow in Incognito** in `chrome://extensions` if you want Incognito windows covered).
  - An ordinary unpacked Chrome extension can be disabled or removed by a user in `chrome://extensions/`. MissionGuard detects disconnection honestly via Native Messaging sync health rather than applying hidden system-wide browser policies.
  - Domain rules match hostnames and subdomains; direct IP addresses or other browsers are not covered.

---

## Release Readiness Test Matrix

### Automated Tests (`.\.venv\Scripts\pytest.exe -v`)

- **Configuration & Logging** (`tests/test_config.py`): Domain normalization/validation, `settings.json` roundtrip, SQLite `DiagnosticLogger`.
- **Video Player & UI** (`tests/test_phase1_ui.py`, `tests/test_phase5_ui_redesign.py`): Missing video fallback, duplicate/cooldown debouncing, deferred `EndOfMedia` & error handling, 7-page redesigned UI, read-only Global Blocklist, Personal Blocklist add/filter/remove.
- **Blocklists & Native Messaging** (`tests/test_phase3_blocklist.py`, `tests/test_phase3_native_messaging.py`): Global dataset loading, subdomain matching, 4-byte Native Messaging framing, `get_config` merging, live Windows named-pipe IPC roundtrip.
- **Health, Tray & Startup** (`tests/test_phase4_health.py`, `tests/test_phase4_startup_tray.py`): Extension/host health inspection, tray state toggle, startup command generation, extension ID validation.

### Manual Verification Checklist

- [ ] Load `extension/` unpacked in Chrome, register Extension ID, click **Sync Settings Now**, and verify **Connected** status on Dashboard.
- [ ] Navigate to a Global Blocklist domain and a Personal Blocklist domain in Chrome; verify page is blocked before load and MP4 plays full-screen.
- [ ] Verify **"Return to Previous Task"** appears after playback ends without freezing.
- [ ] Test **Start with Windows** across a Windows sign-out/reboot.
- [ ] Run `MissionGuard-Setup.exe`, verify Start Menu shortcut, upgrade preservation of `%LOCALAPPDATA%\MissionGuard\`, and clean uninstall.
