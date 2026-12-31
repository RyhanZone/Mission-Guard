"""Local IPC between the Chrome Native Messaging host and the desktop app."""

from __future__ import annotations

import json
import time
from typing import Any

from PySide6.QtCore import QObject, Signal
from PySide6.QtNetwork import QLocalServer, QLocalSocket

from missionguard import IPC_SERVER_NAME


class IpcServer(QObject):
    """Named-pipe IPC server hosted by the running MissionGuard desktop app."""

    blocked_navigation_received = Signal(str, str)
    show_settings_requested = Signal()

    def __init__(self, server_name: str = IPC_SERVER_NAME, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._server_name = server_name
        self._server = QLocalServer(self)
        self._server.newConnection.connect(self._on_new_connection)

    def start(self) -> bool:
        if self._server.listen(self._server_name):
            return True
        QLocalServer.removeServer(self._server_name)
        return self._server.listen(self._server_name)

    def stop(self) -> None:
        if self._server.isListening():
            self._server.close()

    def _on_new_connection(self) -> None:
        while self._server.hasPendingConnections():
            socket = self._server.nextPendingConnection()
            if socket is None:
                continue
            socket.readyRead.connect(lambda s=socket: self._handle_socket(s))
            socket.disconnected.connect(socket.deleteLater)

    def _handle_socket(self, socket: QLocalSocket) -> None:
        raw = bytes(socket.readAll()).decode("utf-8", errors="replace").strip()
        if not raw:
            return
        for line in raw.splitlines():
            response = self._dispatch(line)
            payload = (json.dumps(response) + "\n").encode("utf-8")
            socket.write(payload)
            socket.flush()
        socket.disconnectFromServer()

    def _dispatch(self, raw_line: str) -> dict[str, Any]:
        try:
            msg = json.loads(raw_line)
        except json.JSONDecodeError:
            return {"ok": False, "error": "invalid_json"}

        msg_type = msg.get("type")
        if msg_type == "blocked_navigation":
            domain = str(msg.get("domain", ""))
            matched_rule = str(msg.get("matched_rule", ""))
            self.blocked_navigation_received.emit(domain, matched_rule)
            return {"ok": True, "status": "dispatched"}

        if msg_type == "show_settings":
            self.show_settings_requested.emit()
            return {"ok": True, "status": "shown"}

        if msg_type == "ping":
            return {"ok": True, "status": "alive"}

        return {"ok": False, "error": f"unknown_type:{msg_type}"}


def send_ipc_message(
    payload: dict[str, Any],
    server_name: str = IPC_SERVER_NAME,
    timeout_seconds: float = 2.0,
) -> dict[str, Any] | None:
    """Send a JSON line to the running MissionGuard Windows named pipe without Qt.

    Returns the parsed JSON response dict, or None if the server is unreachable.
    """
    pipe_path = rf"\\.\pipe\{server_name}"
    deadline = time.monotonic() + timeout_seconds
    data = (json.dumps(payload) + "\n").encode("utf-8")

    while time.monotonic() < deadline:
        try:
            with open(pipe_path, "r+b", buffering=0) as pipe:
                pipe.write(data)
                pipe.flush()
                line = pipe.readline().decode("utf-8", errors="replace").strip()
                if not line:
                    return {"ok": True}
                return json.loads(line)
        except (FileNotFoundError, PermissionError, OSError):
            time.sleep(0.1)
    return None
