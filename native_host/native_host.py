"""Chrome Native Messaging host for MissionGuard.

Reads 4-byte length-prefixed UTF-8 JSON messages from stdin and writes
length-prefixed JSON responses to stdout. Keeps everything local.
"""

from __future__ import annotations

import json
import os
import struct
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

# Ensure project root is importable when launched by Chrome
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from missionguard.config import ConfigStore, DiagnosticLogger
from missionguard.ipc import send_ipc_message


def read_native_message(stream=None) -> dict[str, Any] | None:
    """Read a single Chrome Native Messaging frame from stdin."""
    buf = stream or sys.stdin.buffer
    raw_length = buf.read(4)
    if not raw_length or len(raw_length) < 4:
        return None
    message_length = struct.unpack("<I", raw_length)[0]
    if message_length <= 0 or message_length > 10 * 1024 * 1024:
        return None
    raw_message = buf.read(message_length)
    if len(raw_message) < message_length:
        return None
    return json.loads(raw_message.decode("utf-8"))


def write_native_message(message: dict[str, Any], stream=None) -> None:
    """Write a single Chrome Native Messaging frame to stdout."""
    buf = stream or sys.stdout.buffer
    encoded = json.dumps(message, ensure_ascii=False).encode("utf-8")
    buf.write(struct.pack("<I", len(encoded)))
    buf.write(encoded)
    buf.flush()


def _launch_desktop_app_hidden() -> bool:
    """Start the MissionGuard desktop app in the background if not running."""
    python_exe = Path(sys.executable)
    pythonw = python_exe.with_name("pythonw.exe")
    exe = str(pythonw if pythonw.exists() else python_exe)

    creationflags = 0
    if sys.platform == "win32":
        creationflags = (
            getattr(subprocess, "DETACHED_PROCESS", 0x00000008)
            | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x00000200)
        )

    try:
        subprocess.Popen(
            [exe, "-m", "missionguard.app", "--hidden"],
            cwd=str(PROJECT_ROOT),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=creationflags,
        )
        return True
    except OSError:
        return False


def handle_message(
    msg: dict[str, Any],
    config_store: ConfigStore | None = None,
    logger: DiagnosticLogger | None = None,
    auto_launch: bool = True,
) -> dict[str, Any]:
    """Process one Native Messaging request and return a response dict."""
    store = config_store or ConfigStore()
    diag = logger or DiagnosticLogger(data_dir=store.data_dir)
    msg_type = msg.get("type")

    if msg_type == "get_config":
        settings = store.load()
        return {
            "ok": True,
            "enabled": settings.enabled,
            "blocked_domains": settings.blocked_domains,
        }

    if msg_type == "blocked_navigation":
        settings = store.load()
        domain = str(msg.get("domain", ""))
        matched_rule = str(msg.get("matched_rule", ""))

        if not settings.enabled:
            diag.log(
                "info",
                "navigation_ignored_disabled",
                f"Blocked domain {domain} ignored because feature is disabled.",
            )
            return {"ok": True, "status": "disabled"}

        ipc_payload = {
            "type": "blocked_navigation",
            "domain": domain,
            "matched_rule": matched_rule,
        }
        reply = send_ipc_message(ipc_payload, timeout_seconds=0.8)
        if reply is None and auto_launch:
            diag.log(
                "info",
                "native_host_launching_app",
                "Desktop app was not running; launching MissionGuard in background.",
            )
            if _launch_desktop_app_hidden():
                # Give PySide6 app up to 5 seconds to initialize its QLocalServer
                deadline = time.monotonic() + 5.0
                while time.monotonic() < deadline and reply is None:
                    reply = send_ipc_message(ipc_payload, timeout_seconds=0.3)

        if reply and reply.get("ok"):
            return {"ok": True, "status": "interrupted"}

        diag.log(
            "error",
            "ipc_delivery_failed",
            f"Could not deliver blocked_navigation for {domain} to desktop app.",
        )
        return {"ok": False, "error": "desktop_app_unreachable"}

    return {"ok": False, "error": f"unknown_message_type:{msg_type}"}


def main() -> int:
    msg = read_native_message()
    if msg is None:
        return 0
    response = handle_message(msg)
    write_native_message(response)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
