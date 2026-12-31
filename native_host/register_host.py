"""Registers the MissionGuard Chrome Native Messaging host on Windows."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from missionguard import NATIVE_HOST_NAME
from missionguard.config import ConfigStore

NATIVE_HOST_DIR = Path(__file__).resolve().parent
REGISTRY_SUBKEY = rf"Software\Google\Chrome\NativeMessagingHosts\{NATIVE_HOST_NAME}"


def register_native_host(extension_id: str, python_exe: str | None = None) -> Path:
    """Generate launcher + manifest and register in HKCU for Google Chrome."""
    ext_id = extension_id.strip()
    if len(ext_id) != 32 or not ext_id.isalpha():
        raise ValueError(
            "Chrome Extension ID must be a 32-character alphabetic ID from chrome://extensions."
        )

    store = ConfigStore()
    is_frozen = getattr(sys, "frozen", False)
    target_dir = store.data_dir if is_frozen else NATIVE_HOST_DIR
    target_dir.mkdir(parents=True, exist_ok=True)

    launcher_bat = (target_dir / "native_host_launcher.bat").resolve()
    manifest_path = (target_dir / f"{NATIVE_HOST_NAME}.json").resolve()

    if is_frozen:
        exe_path = Path(sys.executable).resolve()
        launcher_content = f'@echo off\r\n"{exe_path}" --native-host %*\r\n'
    else:
        py_path = Path(python_exe or sys.executable).resolve()
        host_script = (NATIVE_HOST_DIR / "native_host.py").resolve()
        launcher_content = f'@echo off\r\n"{py_path}" "{host_script}" %*\r\n'

    launcher_bat.write_text(launcher_content, encoding="utf-8")

    manifest = {
        "name": NATIVE_HOST_NAME,
        "description": "MissionGuard Native Messaging Host",
        "path": str(launcher_bat),
        "type": "stdio",
        "allowed_origins": [f"chrome-extension://{ext_id}/"],
    }
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    if sys.platform == "win32":
        import winreg

        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, REGISTRY_SUBKEY) as key:
            winreg.SetValueEx(key, "", 0, winreg.REG_SZ, str(manifest_path))

    settings = store.load()
    settings.extension_id = ext_id
    store.save(settings)

    return manifest_path


def unregister_native_host() -> bool:
    """Remove the MissionGuard Chrome Native Messaging registration and generated files."""
    removed_reg = False
    if sys.platform == "win32":
        import winreg

        try:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, REGISTRY_SUBKEY)
            removed_reg = True
        except FileNotFoundError:
            pass

    store = ConfigStore()
    for base_dir in (NATIVE_HOST_DIR, store.data_dir):
        for filename in ("native_host_launcher.bat", f"{NATIVE_HOST_NAME}.json"):
            target = base_dir / filename
            if target.exists():
                target.unlink()
    return removed_reg


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Register or unregister MissionGuard Chrome Native Messaging host in Windows Registry."
    )
    parser.add_argument(
        "extension_id",
        nargs="?",
        default=None,
        help="32-character Chrome Extension ID shown on chrome://extensions",
    )
    parser.add_argument(
        "--python",
        dest="python_exe",
        default=None,
        help="Optional path to Python interpreter (defaults to current interpreter).",
    )
    parser.add_argument(
        "--unregister",
        action="store_true",
        help="Remove Native Messaging registry key and generated launcher/manifest.",
    )
    args = parser.parse_args()

    if args.unregister:
        unregister_native_host()
        print(f"Unregistered Native Messaging host: HKCU\\{REGISTRY_SUBKEY}")
        return 0

    if not args.extension_id:
        parser.error("extension_id is required unless --unregister is specified.")

    manifest_path = register_native_host(args.extension_id, python_exe=args.python_exe)
    print(f"Registered Native Messaging host manifest: {manifest_path}")
    print(f"Registry key: HKCU\\{REGISTRY_SUBKEY}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
