"""Runtime health & Chrome Native Messaging integration diagnostics."""

from __future__ import annotations

import json
import sys
import time
from dataclasses import dataclass
from pathlib import Path

from missionguard import NATIVE_HOST_NAME
from missionguard.blocklist import GlobalBlocklistStore
from missionguard.config import AppSettings

REGISTRY_SUBKEY = rf"Software\Google\Chrome\NativeMessagingHosts\{NATIVE_HOST_NAME}"


@dataclass(frozen=True)
class IntegrationHealth:
    protection_enabled: bool
    native_host_registered: bool
    native_host_manifest_valid: bool
    registered_extension_id: str
    native_host_error: str
    extension_connected: bool
    extension_status_label: str
    last_sync_at: str
    sync_error: str
    global_count: int
    global_updated_at: str
    personal_count: int
    recovery_hint: str


def inspect_native_host_registration() -> tuple[bool, bool, str, str]:
    """Return (registered, manifest_valid, extension_id, error_message)."""
    if sys.platform != "win32":
        return False, False, "", "Native Messaging registry check is Windows-only."

    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, REGISTRY_SUBKEY, 0, winreg.KEY_READ) as key:
            manifest_raw, _ = winreg.QueryValueEx(key, "")
    except FileNotFoundError:
        return False, False, "", "Native Messaging host is not registered in Windows Registry."
    except OSError as exc:
        return False, False, "", f"Registry read error: {exc}"

    manifest_path = Path(str(manifest_raw))
    if not manifest_path.is_file():
        return True, False, "", f"Registered manifest not found: {manifest_path}"

    try:
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return True, False, "", f"Invalid manifest JSON: {exc}"

    launcher = Path(str(data.get("path", "")))
    if not launcher.is_file():
        return True, False, "", f"Native host launcher not found: {launcher}"

    origins = data.get("allowed_origins", [])
    ext_id = ""
    if isinstance(origins, list) and origins:
        first = str(origins[0])
        if first.startswith("chrome-extension://"):
            ext_id = first.removeprefix("chrome-extension://").rstrip("/")

    if len(ext_id) != 32:
        return True, False, ext_id, "Manifest allowed_origins does not contain a valid 32-char Extension ID."

    return True, True, ext_id, ""


def inspect_integration_health(
    data_dir: Path,
    settings: AppSettings,
    global_store: GlobalBlocklistStore | None = None,
    stale_after_seconds: float = 180.0,
) -> IntegrationHealth:
    """Inspect current protection, Native Messaging, extension sync, and blocklist health."""
    g_store = global_store or GlobalBlocklistStore()
    registered, manifest_valid, ext_id, host_err = inspect_native_host_registration()

    sync_path = data_dir / "sync_status.json"
    last_sync_at = ""
    sync_ok = False
    sync_err = ""
    last_sync_epoch = 0.0

    if sync_path.is_file():
        try:
            raw = json.loads(sync_path.read_text(encoding="utf-8"))
            last_sync_at = str(raw.get("last_sync_at", ""))
            sync_ok = bool(raw.get("ok", False))
            sync_err = str(raw.get("error", ""))
            last_sync_epoch = float(raw.get("last_sync_epoch", 0.0) or 0.0)
        except (OSError, ValueError, json.JSONDecodeError):
            sync_err = "Could not read sync_status.json"

    age = time.time() - last_sync_epoch if last_sync_epoch > 0 else float("inf")
    if not registered or not manifest_valid:
        ext_connected = False
        ext_label = "Disconnected"
    elif not sync_ok and sync_err:
        ext_connected = False
        ext_label = "Sync Error"
    elif last_sync_epoch > 0 and age <= stale_after_seconds:
        ext_connected = True
        ext_label = "Connected"
    elif last_sync_epoch > 0:
        ext_connected = False
        ext_label = "Stale (Chrome closed or extension disabled)"
    else:
        ext_connected = False
        ext_label = "Awaiting First Sync"

    recovery = ""
    if not registered or not manifest_valid:
        recovery = (
            "Load the unpacked extension in chrome://extensions, copy its 32-character ID, "
            "and register Native Messaging in Diagnostics & About (or run register_host.py)."
        )
    elif sync_err:
        recovery = f"Extension reported a sync error: {sync_err}"
    elif not ext_connected:
        recovery = (
            "Open Google Chrome, ensure the MissionGuard extension is enabled in chrome://extensions, "
            "and click 'Sync Settings Now' in the extension popup."
        )

    return IntegrationHealth(
        protection_enabled=settings.enabled,
        native_host_registered=registered,
        native_host_manifest_valid=manifest_valid,
        registered_extension_id=ext_id or settings.extension_id,
        native_host_error=host_err,
        extension_connected=ext_connected,
        extension_status_label=ext_label,
        last_sync_at=last_sync_at,
        sync_error=sync_err,
        global_count=g_store.metadata.count,
        global_updated_at=g_store.metadata.updated_at,
        personal_count=len(settings.blocked_domains),
        recovery_hint=recovery,
    )
