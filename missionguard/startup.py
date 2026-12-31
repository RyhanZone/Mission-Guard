"""Windows startup registration via HKCU Run registry key."""

from __future__ import annotations

import sys
from pathlib import Path

RUN_KEY_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_VALUE_NAME = "MissionGuard"


def build_startup_command() -> str:
    """Build the command line stored in HKCU Run for silent tray startup."""
    if getattr(sys, "frozen", False):
        return f'"{Path(sys.executable).resolve()}" --hidden'

    python_exe = Path(sys.executable).resolve()
    pythonw = python_exe.with_name("pythonw.exe")
    exe = pythonw if pythonw.exists() else python_exe
    project_root = Path(__file__).resolve().parent.parent
    return f'"{exe}" -m missionguard.app --hidden --cwd "{project_root}"'


def is_start_with_windows_enabled() -> bool:
    if sys.platform != "win32":
        return False
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY_PATH, 0, winreg.KEY_READ) as key:
            value, _ = winreg.QueryValueEx(key, RUN_VALUE_NAME)
            return bool(value)
    except FileNotFoundError:
        return False
    except OSError:
        return False


def set_start_with_windows(enabled: bool) -> tuple[bool, str]:
    """Enable or disable MissionGuard auto-start at Windows login."""
    if sys.platform != "win32":
        return False, "Windows startup registration is only supported on Windows."

    import winreg

    try:
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_KEY_PATH) as key:
            if enabled:
                cmd = build_startup_command()
                winreg.SetValueEx(key, RUN_VALUE_NAME, 0, winreg.REG_SZ, cmd)
                return True, f"Registered startup command: {cmd}"
            try:
                winreg.DeleteValue(key, RUN_VALUE_NAME)
            except FileNotFoundError:
                pass
            return True, "Removed Windows startup entry."
    except OSError as exc:
        return False, f"Failed to update Windows startup registry: {exc}"
