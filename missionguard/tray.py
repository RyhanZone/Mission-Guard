"""Windows system tray icon and menu for MissionGuard."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QAction, QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QMenu, QSystemTrayIcon


def create_tray_icon() -> QIcon:
    """Create a clean programmatic tray icon (no external asset dependency)."""
    pixmap = QPixmap(64, 64)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setBrush(QColor("#2563eb"))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawEllipse(4, 4, 56, 56)
    painter.setBrush(QColor("#ffffff"))
    painter.drawEllipse(20, 20, 24, 24)
    painter.end()
    return QIcon(pixmap)


class MissionGuardTray(QSystemTrayIcon):
    """System tray controller keeping MissionGuard alive in the background."""

    open_settings_requested = Signal()
    toggle_enabled_requested = Signal()
    test_playback_requested = Signal()
    quit_requested = Signal()

    def __init__(self, enabled: bool = True, parent=None) -> None:
        super().__init__(create_tray_icon(), parent)
        self.setToolTip("MissionGuard — Focus Interruption")

        self._menu = QMenu()
        self._status_action = QAction(self._menu)
        self._status_action.setEnabled(False)

        self._toggle_action = QAction(self._menu)
        self._toggle_action.triggered.connect(self.toggle_enabled_requested.emit)

        open_action = QAction("Open Settings", self._menu)
        open_action.triggered.connect(self.open_settings_requested.emit)

        test_action = QAction("Test Video Playback", self._menu)
        test_action.triggered.connect(self.test_playback_requested.emit)

        quit_action = QAction("Quit", self._menu)
        quit_action.triggered.connect(self.quit_requested.emit)

        self._menu.addAction(self._status_action)
        self._menu.addSeparator()
        self._menu.addAction(self._toggle_action)
        self._menu.addAction(open_action)
        self._menu.addAction(test_action)
        self._menu.addSeparator()
        self._menu.addAction(quit_action)

        self.setContextMenu(self._menu)
        self.activated.connect(self._on_activated)
        self.update_enabled_state(enabled)

    def update_enabled_state(self, enabled: bool) -> None:
        self._status_action.setText(f"Status: {'Enabled' if enabled else 'Disabled'}")
        self._toggle_action.setText(
            "Disable Interruption" if enabled else "Enable Interruption"
        )

    def _on_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            self.open_settings_requested.emit()
