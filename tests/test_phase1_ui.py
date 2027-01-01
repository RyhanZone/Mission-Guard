"""Phase 1 tests for FocusVideoWindow and SettingsWindow."""

from pathlib import Path
import os
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtMultimedia import QMediaPlayer
from PySide6.QtWidgets import QApplication

from missionguard.config import AppSettings, ConfigStore, DiagnosticLogger
from missionguard.settings_window import SettingsWindow
from missionguard.video_player import FocusVideoWindow


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


def test_video_window_missing_file_and_dedup(qapp, tmp_path: Path):
    logger = DiagnosticLogger(data_dir=tmp_path)
    win = FocusVideoWindow(logger=logger)

    # Trigger with non-existent file -> still opens fallback card
    opened = win.trigger(str(tmp_path / "missing.mp4"), domain="example.com", cooldown_seconds=3)
    assert opened is True
    assert win.is_active is True

    # Rapid duplicate trigger while active must be debounced
    dup = win.trigger(str(tmp_path / "missing.mp4"), domain="example.com", cooldown_seconds=3)
    assert dup is False

    # Dismiss -> enforces cooldown for non-test triggers
    win.dismiss()
    assert win.is_active is False

    cooldown_blocked = win.trigger(str(tmp_path / "missing.mp4"), domain="example.com", cooldown_seconds=10)
    assert cooldown_blocked is False

    # Test playback bypasses cooldown
    test_opened = win.trigger(str(tmp_path / "missing.mp4"), is_test=True)
    assert test_opened is True
    win.dismiss()

    logs = logger.get_recent()
    events = [entry["event"] for entry in logs]
    assert "video_missing" in events
    assert "interruption_debounced" in events
    assert "interruption_cooldown" in events


def test_video_window_end_of_media_and_error(qapp, tmp_path: Path, monkeypatch):
    logger = DiagnosticLogger(data_dir=tmp_path)
    win = FocusVideoWindow(logger=logger)

    # Create a dummy file to exercise playback state transitions without spawning FFmpeg on fake bytes
    dummy_mp4 = tmp_path / "sample.mp4"
    dummy_mp4.write_bytes(b"not-a-real-mp4")

    monkeypatch.setattr(win._media_player, "play", lambda: None)
    monkeypatch.setattr(win._media_player, "stop", lambda: None)
    monkeypatch.setattr(win._media_player, "setSource", lambda _url: None)

    opened = win.trigger(str(dummy_mp4), domain="example.com")
    assert opened is True

    # Simulate EndOfMedia transition (deferred via QTimer.singleShot(0, ...))
    win._on_media_status_changed(QMediaPlayer.MediaStatus.EndOfMedia)
    qapp.processEvents()
    assert win._stack.currentWidget() is win._card_container
    assert "Return to Previous Task" in win._return_btn.text()
    assert any(e["event"] == "playback_finished" for e in logger.get_recent())

    # Simulate playback error on a fresh trigger
    win.dismiss()
    qapp.processEvents()
    assert win.trigger(str(dummy_mp4), domain="example.com", is_test=True) is True
    win._on_player_error(QMediaPlayer.Error.FormatError, "Unsupported format")
    qapp.processEvents()
    assert win._stack.currentWidget() is win._card_container
    assert win._settings_btn.isVisible() is True

    win.dismiss()
    qapp.processEvents()


def test_settings_window_controls(qapp, tmp_path: Path):
    store = ConfigStore(data_dir=tmp_path)
    logger = DiagnosticLogger(data_dir=tmp_path)
    startup_calls: list[bool] = []

    def fake_startup(enabled: bool) -> tuple[bool, str]:
        startup_calls.append(enabled)
        return True, "OK"

    win = SettingsWindow(config_store=store, logger=logger, startup_setter=fake_startup)
    win._domain_input.setText("https://Example.COM/page")
    win._add_domain()
    assert store.load().blocked_domains == ["example.com"]

    win._enabled_checkbox.setChecked(False)
    assert store.load().enabled is False

    win._startup_checkbox.setChecked(True)
    assert startup_calls == [True]
    assert store.load().start_with_windows is True

    # Remove domain
    win._domains_list.setCurrentRow(0)
    win._domains_list.item(0).setSelected(True)
    win._remove_selected_domain()
    assert store.load().blocked_domains == []

    win.set_force_quit(True)
    win.close()
