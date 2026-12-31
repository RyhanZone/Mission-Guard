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

    py_path = Path(python_exe or sys.executable).resolve()
    host_script = (NATIVE_HOST_DIR / "native_host.py").resolve()
    launcher_bat = (NATIVE_HOST_DIR / "native_host_launcher.bat").resolve()
    manifest_path = (NATIVE_HOST_DIR / f"{NATIVE_HOST_NAME}.json").resolve()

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

    store = ConfigStore()
    settings = store.load()
    settings.extension_id = ext_id
    store.save(settings)

    return manifest_path


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Register MissionGuard Chrome Native Messaging host in Windows Registry."
    )
    parser.add_argument(
        "extension_id",
        help="32-character Chrome Extension ID shown on chrome://extensions",
    )
    parser.add_argument(
        "--python",
        dest="python_exe",
        default=None,
        help="Optional path to Python interpreter (defaults to current interpreter).",
    )
    args = parser.parse_args()

    manifest_path = register_native_host(args.extension_id, python_exe=args.python_exe)
    print(f"Registered Native Messaging host manifest: {manifest_path}")
    print(f"Registry key: HKCU\\{REGISTRY_SUBKEY}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
