"""Chrome Native Messaging host for MissionGuard.

Reads 4-byte length-prefixed UTF-8 JSON messages from stdin and writes
length-prefixed JSON responses to stdout. Keeps everything local.
"""

from __future__ import annotations

import json
import struct
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

# Ensure project root is importable when launched by Chrome
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from missionguard.blocklist import GlobalBlocklistStore, merge_effective_domains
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


def _write_sync_status(
    data_dir: Path,
    ok: bool,
    global_count: int,
    personal_count: int,
    effective_count: int,
    error: str = "",
) -> None:
    status_path = data_dir / "sync_status.json"
    payload = {
        "last_sync_at": datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M:%S"),
        "last_sync_epoch": time.time(),
        "ok": ok,
        "global_count": global_count,
        "personal_count": personal_count,
        "effective_count": effective_count,
        "error": error,
    }
    tmp = status_path.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    tmp.replace(status_path)


def _launch_desktop_app_hidden() -> bool:
    """Start the MissionGuard desktop app in the background if not running."""
    if getattr(sys, "frozen", False):
        cmd = [str(Path(sys.executable).resolve()), "--hidden"]
        cwd = str(Path(sys.executable).resolve().parent)
    else:
        python_exe = Path(sys.executable)
        pythonw = python_exe.with_name("pythonw.exe")
        exe = str(pythonw if pythonw.exists() else python_exe)
        cmd = [exe, "-m", "missionguard.app", "--hidden"]
        cwd = str(PROJECT_ROOT)

    creationflags = 0
    if sys.platform == "win32":
        creationflags = (
            getattr(subprocess, "DETACHED_PROCESS", 0x00000008)
            | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x00000200)
        )

    try:
        subprocess.Popen(
            cmd,
            cwd=cwd,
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
    global_store: GlobalBlocklistStore | None = None,
    auto_launch: bool = True,
) -> dict[str, Any]:
    """Process one Native Messaging request and return a response dict."""
    store = config_store or ConfigStore()
    diag = logger or DiagnosticLogger(data_dir=store.data_dir)
    g_store = global_store or GlobalBlocklistStore()
    msg_type = msg.get("type")

    if msg_type == "get_config":
        settings = store.load()
        global_domains = list(g_store.domains)
        personal_domains = list(settings.blocked_domains)
        effective_domains = merge_effective_domains(global_domains, personal_domains)
        _write_sync_status(
            store.data_dir,
            ok=True,
            global_count=len(global_domains),
            personal_count=len(personal_domains),
            effective_count=len(effective_domains),
        )
        return {
            "ok": True,
            "enabled": settings.enabled,
            "global_domains": global_domains,
            "personal_domains": personal_domains,
            "blocked_domains": effective_domains,
            "global_updated_at": g_store.metadata.updated_at,
        }

    if msg_type == "sync_status":
        ok = bool(msg.get("ok", False))
        error = str(msg.get("error", ""))
        settings = store.load()
        global_domains = list(g_store.domains)
        personal_domains = list(settings.blocked_domains)
        effective_domains = merge_effective_domains(global_domains, personal_domains)
        _write_sync_status(
            store.data_dir,
            ok=ok,
            global_count=len(global_domains),
            personal_count=len(personal_domains),
            effective_count=len(effective_domains),
            error=error,
        )
        if not ok and error:
            diag.log("error", "extension_rule_sync_failed", error)
        return {"ok": True}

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
