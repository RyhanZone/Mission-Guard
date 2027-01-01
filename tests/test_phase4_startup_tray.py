"""Phase 4 tests for Windows startup command, system tray, and host registration."""

import os
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from missionguard.startup import build_startup_command
from missionguard.tray import MissionGuardTray
from native_host.register_host import register_native_host


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


def test_build_startup_command_includes_hidden():
    cmd = build_startup_command()
    assert "--hidden" in cmd
    assert "missionguard.app" in cmd


def test_tray_state_toggle(qapp):
    tray = MissionGuardTray(enabled=True)
    assert "Enabled" in tray._status_action.text()
    assert "Disable" in tray._toggle_action.text()

    tray.update_enabled_state(False)
    assert "Disabled" in tray._status_action.text()
    assert "Enable" in tray._toggle_action.text()
    tray.hide()
    tray.deleteLater()
    qapp.processEvents()


def test_register_native_host_rejects_invalid_id():
    with pytest.raises(ValueError):
        register_native_host("too-short")
