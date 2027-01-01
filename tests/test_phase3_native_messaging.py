"""Phase 3 tests for Chrome Native Messaging framing and local IPC named pipe."""

import io
import json
import os
import struct
import threading
from pathlib import Path
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from missionguard.config import AppSettings, ConfigStore, DiagnosticLogger
from missionguard.ipc import IpcServer, send_ipc_message
from native_host.native_host import (
    handle_message,
    read_native_message,
    write_native_message,
)


@pytest.fixture(scope="session")
def qcore():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


def test_native_messaging_framing_roundtrip():
    buf = io.BytesIO()
    payload = {"type": "get_config", "extra": "MissionGuard"}
    write_native_message(payload, stream=buf)

    buf.seek(0)
    raw_len = buf.read(4)
    assert struct.unpack("<I", raw_len)[0] == len(json.dumps(payload).encode("utf-8"))

    buf.seek(0)
    decoded = read_native_message(stream=buf)
    assert decoded == payload


def test_handle_message_get_config_and_disabled(tmp_path: Path):
    store = ConfigStore(data_dir=tmp_path)
    store.save(AppSettings(enabled=False, blocked_domains=["example.com"]))
    logger = DiagnosticLogger(data_dir=tmp_path)

    cfg = handle_message({"type": "get_config"}, config_store=store, logger=logger)
    assert cfg["ok"] is True
    assert cfg["enabled"] is False
    assert cfg["personal_domains"] == ["example.com"]
    assert "example.com" in cfg["blocked_domains"]
    assert len(cfg["global_domains"]) > 0

    nav = handle_message(
        {"type": "blocked_navigation", "domain": "example.com", "matched_rule": "example.com"},
        config_store=store,
        logger=logger,
        auto_launch=False,
    )
    assert nav == {"ok": True, "status": "disabled"}


def test_ipc_server_named_pipe_roundtrip(qcore):
    pipe_name = f"MissionGuardTestIPC_{os.getpid()}"
    server = IpcServer(server_name=pipe_name)
    assert server.start() is True

    received: list[tuple[str, str]] = []
    server.blocked_navigation_received.connect(lambda d, r: received.append((d, r)))

    client_result: dict = {}

    def run_client():
        client_result["ping"] = send_ipc_message({"type": "ping"}, server_name=pipe_name, timeout_seconds=2.0)
        client_result["nav"] = send_ipc_message(
            {"type": "blocked_navigation", "domain": "sub.example.com", "matched_rule": "example.com"},
            server_name=pipe_name,
            timeout_seconds=2.0,
        )

    t = threading.Thread(target=run_client, daemon=True)
    t.start()

    # Pump Qt event loop briefly while client thread communicates
    timer = QTimer()
    timer.setSingleShot(True)
    timer.timeout.connect(qcore.quit)
    timer.start(1500)
    while t.is_alive():
        qcore.processEvents()
        t.join(timeout=0.05)

    server.stop()

    assert client_result.get("ping") == {"ok": True, "status": "alive"}
    assert client_result.get("nav") == {"ok": True, "status": "dispatched"}
    assert received == [("sub.example.com", "example.com")]
