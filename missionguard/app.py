"""Main desktop application entry point for MissionGuard."""

from __future__ import annotations

import argparse
import os
import sys

if "--native-host" in sys.argv:
    from native_host.native_host import main as _native_host_main

    raise SystemExit(_native_host_main())

from PySide6.QtWidgets import QApplication

from missionguard import APP_NAME
from missionguard.config import AppSettings, ConfigStore, DiagnosticLogger
from missionguard.ipc import IpcServer, send_ipc_message
from missionguard.settings_window import SettingsWindow
from missionguard.startup import set_start_with_windows
from missionguard.tray import MissionGuardTray
from missionguard.video_player import FocusVideoWindow


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="MissionGuard Desktop App")
    parser.add_argument(
        "--hidden",
        action="store_true",
        help="Start minimized in the system tray without opening the Settings window.",
    )
    parser.add_argument(
        "--cwd",
        default=None,
        help="Optional working directory (used by Windows startup).",
    )
    args = parser.parse_args(argv)

    if args.cwd and os.path.isdir(args.cwd):
        os.chdir(args.cwd)

    # Single-instance check: if already running, ask existing instance to show settings
    existing = send_ipc_message({"type": "ping"}, timeout_seconds=0.25)
    if existing and existing.get("ok"):
        if not args.hidden:
            send_ipc_message({"type": "show_settings"}, timeout_seconds=0.5)
        return 0

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setQuitOnLastWindowClosed(False)

    config_store = ConfigStore()
    logger = DiagnosticLogger(data_dir=config_store.data_dir)
    settings = config_store.load()

    video_window = FocusVideoWindow(logger=logger)
    settings_window = SettingsWindow(
        config_store=config_store,
        logger=logger,
        startup_setter=set_start_with_windows,
    )
    tray = MissionGuardTray(enabled=settings.enabled)

    ipc_server = IpcServer()
    if not ipc_server.start():
        logger.log("error", "ipc_start_failed", "Could not start local IPC named pipe server.")
    else:
        logger.log("info", "app_started", f"MissionGuard started (hidden={args.hidden}).")

    def show_settings() -> None:
        settings_window.reload_settings()
        settings_window.refresh_logs()
        settings_window.showNormal()
        settings_window.raise_()
        settings_window.activateWindow()

    def trigger_video(domain: str = "", is_test: bool = False) -> None:
        current = config_store.load()
        if not is_test and not current.enabled:
            logger.log("info", "interruption_skipped", f"Disabled (domain={domain})")
            return
        video_window.trigger(
            video_path=current.video_path,
            domain=domain,
            cooldown_seconds=current.cooldown_seconds,
            is_test=is_test,
        )
        if settings_window.isVisible():
            settings_window.refresh_logs()

    def on_blocked_navigation(domain: str, matched_rule: str) -> None:
        logger.log(
            "info",
            "blocked_navigation",
            f"Detected blocked domain={domain} (rule={matched_rule})",
        )
        trigger_video(domain=domain, is_test=False)

    def on_toggle_enabled_from_tray() -> None:
        current = config_store.load()
        current.enabled = not current.enabled
        config_store.save(current)
        tray.update_enabled_state(current.enabled)
        settings_window.reload_settings()
        logger.log("info", "feature_toggled", f"Interruption enabled={current.enabled} (tray)")
        settings_window.refresh_logs()

    def on_settings_changed(updated: AppSettings) -> None:
        tray.update_enabled_state(updated.enabled)

    def on_quit() -> None:
        logger.log("info", "app_quit", "MissionGuard exiting from system tray.")
        ipc_server.stop()
        video_window.dismiss()
        settings_window.set_force_quit(True)
        settings_window.close()
        tray.hide()
        app.quit()

    ipc_server.blocked_navigation_received.connect(on_blocked_navigation)
    ipc_server.show_settings_requested.connect(show_settings)

    video_window.open_settings_requested.connect(show_settings)
    settings_window.test_playback_requested.connect(lambda: trigger_video(is_test=True))
    settings_window.settings_changed.connect(on_settings_changed)

    tray.open_settings_requested.connect(show_settings)
    tray.toggle_enabled_requested.connect(on_toggle_enabled_from_tray)
    tray.test_playback_requested.connect(lambda: trigger_video(is_test=True))
    tray.quit_requested.connect(on_quit)

    tray.show()
    if not args.hidden:
        show_settings()

    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
