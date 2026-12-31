"""Full-screen PySide6 + Qt Multimedia video interruption window."""

from __future__ import annotations

import time
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QCloseEvent, QKeyEvent
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtMultimediaWidgets import QVideoWidget
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QStackedLayout,
    QVBoxLayout,
    QWidget,
)

from missionguard.config import DiagnosticLogger


class FocusVideoWindow(QWidget):
    """Full-screen overlay that plays the motivational MP4 video on interruption."""

    dismissed = Signal()
    open_settings_requested = Signal()

    def __init__(self, logger: DiagnosticLogger | None = None) -> None:
        super().__init__()
        self._logger = logger
        self._active = False
        self._completion_pending = False
        self._last_dismissed_at = 0.0
        self._current_domain = ""

        self.setWindowTitle("MissionGuard — Focus Interruption")
        self.setWindowFlags(
            Qt.WindowType.Window
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
        )
        self.setStyleSheet("background-color: #0b0f17; color: #f1f5f9;")

        self._stack = QStackedLayout(self)
        self._stack.setContentsMargins(0, 0, 0, 0)

        # Page 0: Video playback surface
        self._video_container = QWidget()
        video_layout = QVBoxLayout(self._video_container)
        video_layout.setContentsMargins(0, 0, 0, 0)
        self._video_widget = QVideoWidget()
        self._video_widget.setStyleSheet("background-color: #000000;")
        video_layout.addWidget(self._video_widget)
        self._stack.addWidget(self._video_container)

        # Page 1: Post-playback or error fallback card
        self._card_container = QWidget()
        card_outer = QVBoxLayout(self._card_container)
        card_outer.setAlignment(Qt.AlignmentFlag.AlignCenter)

        card = QWidget()
        card.setMaximumWidth(560)
        card.setStyleSheet(
            "background-color: #151c28; border: 1px solid #2a3548; "
            "border-radius: 12px; padding: 32px;"
        )
        card_layout = QVBoxLayout(card)
        card_layout.setSpacing(16)

        self._title_label = QLabel("Stay Focused")
        self._title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._title_label.setStyleSheet(
            "font-size: 26px; font-weight: 700; color: #ffffff; border: none; padding: 0;"
        )

        self._message_label = QLabel("")
        self._message_label.setWordWrap(True)
        self._message_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._message_label.setStyleSheet(
            "font-size: 15px; color: #cbd5e1; border: none; padding: 0;"
        )

        btn_row = QHBoxLayout()
        btn_row.setSpacing(12)
        btn_row.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self._return_btn = QPushButton("Return to Previous Task")
        self._return_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._return_btn.setStyleSheet(
            "QPushButton { background-color: #2563eb; color: #ffffff; font-size: 15px; "
            "font-weight: 600; padding: 12px 24px; border-radius: 8px; border: none; }"
            "QPushButton:hover { background-color: #1d4ed8; }"
        )
        self._return_btn.clicked.connect(self.dismiss)

        self._settings_btn = QPushButton("Open Settings")
        self._settings_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._settings_btn.setStyleSheet(
            "QPushButton { background-color: #334155; color: #f8fafc; font-size: 15px; "
            "font-weight: 600; padding: 12px 20px; border-radius: 8px; border: none; }"
            "QPushButton:hover { background-color: #475569; }"
        )
        self._settings_btn.clicked.connect(self._on_open_settings)
        self._settings_btn.hide()

        btn_row.addWidget(self._return_btn)
        btn_row.addWidget(self._settings_btn)

        card_layout.addWidget(self._title_label)
        card_layout.addWidget(self._message_label)
        card_layout.addLayout(btn_row)
        card_outer.addWidget(card)
        self._stack.addWidget(self._card_container)

        # Qt Multimedia setup
        self._audio_output = QAudioOutput(self)
        self._audio_output.setVolume(1.0)
        self._media_player = QMediaPlayer(self)
        self._media_player.setAudioOutput(self._audio_output)
        self._media_player.setVideoOutput(self._video_widget)

        self._media_player.mediaStatusChanged.connect(self._on_media_status_changed)
        self._media_player.errorOccurred.connect(self._on_player_error)

    @property
    def is_active(self) -> bool:
        return self._active or self.isVisible()

    def trigger(
        self,
        video_path: str,
        domain: str = "",
        cooldown_seconds: int = 3,
        is_test: bool = False,
    ) -> bool:
        """Open full-screen interruption and play the selected MP4 video.

        Returns True if the interruption window was opened, False if debounced.
        """
        if self.is_active:
            if self._logger:
                self._logger.log(
                    "info",
                    "interruption_debounced",
                    f"Ignored duplicate trigger while window is active (domain={domain or 'test'})",
                )
            return False

        now = time.monotonic()
        if not is_test and (now - self._last_dismissed_at) < cooldown_seconds:
            if self._logger:
                self._logger.log(
                    "info",
                    "interruption_cooldown",
                    f"Ignored rapid trigger within {cooldown_seconds}s cooldown (domain={domain})",
                )
            return False

        self._active = True
        self._completion_pending = False
        self._current_domain = domain

        path_obj = Path(video_path) if video_path else None
        if not path_obj or not path_obj.is_file():
            reason = (
                "No motivational video is configured."
                if not video_path
                else f"Motivational video file not found:\n{video_path}"
            )
            if self._logger:
                self._logger.log("error", "video_missing", reason)
            self._show_card(
                title="Focus Interruption",
                message=self._format_context_prefix(domain, is_test) + reason,
                show_settings=True,
            )
            self._present_fullscreen()
            return True

        self._settings_btn.hide()
        self._stack.setCurrentWidget(self._video_container)
        self._present_fullscreen()

        self._media_player.setSource(QUrl.fromLocalFile(str(path_obj.resolve())))
        self._media_player.play()

        if self._logger:
            self._logger.log(
                "info",
                "playback_started" if not is_test else "test_playback_started",
                f"Playing {path_obj.name} (domain={domain or 'manual_test'})",
            )
        return True

    def _present_fullscreen(self) -> None:
        self.showFullScreen()
        self.raise_()
        self.activateWindow()

    def _format_context_prefix(self, domain: str, is_test: bool) -> str:
        if is_test:
            return "Test playback.\n\n"
        if domain:
            return f"Navigation to {domain} was interrupted.\n\n"
        return ""

    def _show_card(self, title: str, message: str, show_settings: bool = False) -> None:
        self._title_label.setText(title)
        self._message_label.setText(message)
        self._settings_btn.setVisible(show_settings)
        self._stack.setCurrentWidget(self._card_container)
        self._return_btn.setFocus()

    def _on_media_status_changed(self, status: QMediaPlayer.MediaStatus) -> None:
        if (
            status == QMediaPlayer.MediaStatus.EndOfMedia
            and self._active
            and not self._completion_pending
        ):
            # Defer UI/player teardown out of QMediaPlayer's signal emission to avoid
            # deadlocking the Qt/D3D11 video sink on Windows when hiding QVideoWidget.
            self._completion_pending = True
            QTimer.singleShot(0, self._handle_end_of_media)

    def _handle_end_of_media(self) -> None:
        if not self._active:
            return
        if self._media_player.playbackState() != QMediaPlayer.PlaybackState.StoppedState:
            self._media_player.stop()
        self._media_player.setSource(QUrl())

        prefix = (
            f"Navigation to {self._current_domain} was interrupted."
            if self._current_domain
            else "Video playback finished."
        )
        self._show_card(
            title="Stay Focused",
            message=f"{prefix}\nClick below when you are ready to return to your previous task.",
            show_settings=False,
        )
        if self._logger:
            self._logger.log("info", "playback_finished", prefix)

    def _on_player_error(self, error: QMediaPlayer.Error, error_string: str) -> None:
        if not self._active or self._completion_pending:
            return
        self._completion_pending = True
        detail = error_string or str(error)
        QTimer.singleShot(0, lambda d=detail: self._handle_player_error(d))

    def _handle_player_error(self, detail: str) -> None:
        if not self._active:
            return
        if self._media_player.playbackState() != QMediaPlayer.PlaybackState.StoppedState:
            self._media_player.stop()
        self._media_player.setSource(QUrl())
        if self._logger:
            self._logger.log("error", "playback_error", detail)
        self._show_card(
            title="Video Playback Error",
            message=f"Could not play the selected motivational video.\n\nDetails: {detail}",
            show_settings=True,
        )

    def _on_open_settings(self) -> None:
        self.dismiss()
        self.open_settings_requested.emit()

    def dismiss(self) -> None:
        if self._media_player.playbackState() != QMediaPlayer.PlaybackState.StoppedState:
            self._media_player.stop()
        self._media_player.setSource(QUrl())
        self._active = False
        self._completion_pending = False
        self._last_dismissed_at = time.monotonic()
        if self.isFullScreen():
            self.showNormal()
        self.hide()
        self.dismissed.emit()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        # Allow Esc/Enter/Space to dismiss only once the completion/error card is shown.
        if (
            self._stack.currentWidget() is self._card_container
            and event.key() in (Qt.Key.Key_Escape, Qt.Key.Key_Return, Qt.Key.Key_Space)
        ):
            self.dismiss()
            event.accept()
            return
        super().keyPressEvent(event)

    def closeEvent(self, event: QCloseEvent) -> None:
        self.dismiss()
        event.accept()
