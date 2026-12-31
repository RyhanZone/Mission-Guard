"""Minimal Settings Window for MissionGuard."""

from __future__ import annotations

from pathlib import Path
from typing import Callable

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import (
    QCheckBox,
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from missionguard.config import (
    AppSettings,
    ConfigStore,
    DiagnosticLogger,
    normalize_domain,
)


class SettingsWindow(QMainWindow):
    """Main settings UI containing only the 6 essential controls."""

    test_playback_requested = Signal()
    settings_changed = Signal(object)

    def __init__(
        self,
        config_store: ConfigStore,
        logger: DiagnosticLogger,
        startup_setter: Callable[[bool], tuple[bool, str]] | None = None,
    ) -> None:
        super().__init__()
        self._config_store = config_store
        self._logger = logger
        self._startup_setter = startup_setter
        self._force_quit = False
        self._settings: AppSettings = self._config_store.load()

        self.setWindowTitle("MissionGuard — Settings")
        self.setMinimumSize(640, 620)

        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setSpacing(12)
        root.setContentsMargins(16, 16, 16, 16)

        # 1. Select motivational video
        video_group = QGroupBox("Motivational Video")
        video_layout = QVBoxLayout(video_group)
        video_row = QHBoxLayout()
        self._video_path_edit = QLineEdit()
        self._video_path_edit.setReadOnly(True)
        self._video_path_edit.setPlaceholderText("No video selected...")
        select_video_btn = QPushButton("Select Video...")
        select_video_btn.clicked.connect(self._select_video)
        video_row.addWidget(self._video_path_edit, stretch=1)
        video_row.addWidget(select_video_btn)
        self._video_status_label = QLabel("")
        self._video_status_label.setStyleSheet("color: #64748b; font-size: 12px;")
        video_layout.addLayout(video_row)
        video_layout.addWidget(self._video_status_label)
        root.addWidget(video_group)

        # 2. Manage blocked domains
        domains_group = QGroupBox("Blocked Domains")
        domains_layout = QVBoxLayout(domains_group)
        add_row = QHBoxLayout()
        self._domain_input = QLineEdit()
        self._domain_input.setPlaceholderText("Enter domain (e.g. example.com)")
        self._domain_input.returnPressed.connect(self._add_domain)
        add_btn = QPushButton("Add")
        add_btn.clicked.connect(self._add_domain)
        add_row.addWidget(self._domain_input, stretch=1)
        add_row.addWidget(add_btn)

        self._domains_list = QListWidget()
        remove_btn = QPushButton("Remove Selected")
        remove_btn.clicked.connect(self._remove_selected_domain)

        domains_layout.addLayout(add_row)
        domains_layout.addWidget(self._domains_list, stretch=1)
        domains_layout.addWidget(remove_btn, alignment=Qt.AlignmentFlag.AlignRight)
        root.addWidget(domains_group, stretch=1)

        # 3 & 4 & 5. Enable/disable, Test playback, Start with Windows
        controls_group = QGroupBox("Behavior & Startup")
        controls_layout = QVBoxLayout(controls_group)

        top_controls = QHBoxLayout()
        self._enabled_checkbox = QCheckBox("Enable focus interruption")
        self._enabled_checkbox.toggled.connect(self._on_enabled_toggled)

        test_btn = QPushButton("Test Video Playback")
        test_btn.clicked.connect(self.test_playback_requested.emit)

        top_controls.addWidget(self._enabled_checkbox)
        top_controls.addStretch(1)
        top_controls.addWidget(test_btn)

        self._startup_checkbox = QCheckBox("Start with Windows")
        self._startup_checkbox.toggled.connect(self._on_startup_toggled)

        controls_layout.addLayout(top_controls)
        controls_layout.addWidget(self._startup_checkbox)
        root.addWidget(controls_group)

        # 6. View basic diagnostic logs
        logs_group = QGroupBox("Diagnostic Logs")
        logs_layout = QVBoxLayout(logs_group)
        self._logs_view = QPlainTextEdit()
        self._logs_view.setReadOnly(True)
        self._logs_view.setMaximumBlockCount(500)
        self._logs_view.setStyleSheet("font-family: Consolas, monospace; font-size: 11px;")

        log_btn_row = QHBoxLayout()
        log_btn_row.addStretch(1)
        refresh_logs_btn = QPushButton("Refresh")
        refresh_logs_btn.clicked.connect(self.refresh_logs)
        clear_logs_btn = QPushButton("Clear Logs")
        clear_logs_btn.clicked.connect(self._clear_logs)
        log_btn_row.addWidget(refresh_logs_btn)
        log_btn_row.addWidget(clear_logs_btn)

        logs_layout.addWidget(self._logs_view, stretch=1)
        logs_layout.addLayout(log_btn_row)
        root.addWidget(logs_group, stretch=1)

        self._apply_settings_to_ui()
        self.refresh_logs()

    def set_force_quit(self, value: bool) -> None:
        self._force_quit = value

    def reload_settings(self) -> None:
        self._settings = self._config_store.load()
        self._apply_settings_to_ui()

    def _apply_settings_to_ui(self) -> None:
        self._video_path_edit.setText(self._settings.video_path)
        self._update_video_status()

        self._domains_list.clear()
        for domain in self._settings.blocked_domains:
            self._domains_list.addItem(domain)

        self._enabled_checkbox.blockSignals(True)
        self._enabled_checkbox.setChecked(self._settings.enabled)
        self._enabled_checkbox.blockSignals(False)

        self._startup_checkbox.blockSignals(True)
        self._startup_checkbox.setChecked(self._settings.start_with_windows)
        self._startup_checkbox.blockSignals(False)

    def _update_video_status(self) -> None:
        path = self._settings.video_path
        if not path:
            self._video_status_label.setText("Status: No video selected.")
        elif Path(path).is_file():
            self._video_status_label.setText("Status: Ready")
        else:
            self._video_status_label.setText("Status: File not found at configured path.")

    def _save_and_notify(self) -> None:
        self._config_store.save(self._settings)
        self.settings_changed.emit(self._settings)

    def _select_video(self) -> None:
        start_dir = (
            str(Path(self._settings.video_path).parent)
            if self._settings.video_path
            else str(Path.home())
        )
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Select Motivational Video",
            start_dir,
            "Video Files (*.mp4 *.m4v *.mov *.avi *.mkv);;All Files (*)",
        )
        if not file_path:
            return
        self._settings.video_path = file_path
        self._video_path_edit.setText(file_path)
        self._update_video_status()
        self._save_and_notify()
        self._logger.log("info", "video_selected", f"Selected video: {file_path}")
        self.refresh_logs()

    def _add_domain(self) -> None:
        raw = self._domain_input.text()
        try:
            domain = normalize_domain(raw)
        except ValueError as exc:
            QMessageBox.warning(self, "Invalid Domain", str(exc))
            return

        if domain in self._settings.blocked_domains:
            QMessageBox.information(self, "Duplicate Domain", f"{domain} is already in the list.")
            return

        self._settings.blocked_domains.append(domain)
        self._domains_list.addItem(domain)
        self._domain_input.clear()
        self._save_and_notify()
        self._logger.log("info", "domain_added", f"Added blocked domain: {domain}")
        self.refresh_logs()

    def _remove_selected_domain(self) -> None:
        selected = self._domains_list.selectedItems()
        if not selected:
            return
        removed: list[str] = []
        for item in selected:
            domain = item.text()
            if domain in self._settings.blocked_domains:
                self._settings.blocked_domains.remove(domain)
                removed.append(domain)
            row = self._domains_list.row(item)
            self._domains_list.takeItem(row)
        if removed:
            self._save_and_notify()
            self._logger.log("info", "domain_removed", f"Removed: {', '.join(removed)}")
            self.refresh_logs()

    def _on_enabled_toggled(self, checked: bool) -> None:
        self._settings.enabled = checked
        self._save_and_notify()
        self._logger.log("info", "feature_toggled", f"Interruption enabled={checked}")
        self.refresh_logs()

    def _on_startup_toggled(self, checked: bool) -> None:
        if self._startup_setter is not None:
            ok, msg = self._startup_setter(checked)
            if not ok:
                QMessageBox.warning(self, "Startup Configuration Error", msg)
                self._startup_checkbox.blockSignals(True)
                self._startup_checkbox.setChecked(not checked)
                self._startup_checkbox.blockSignals(False)
                self._logger.log("error", "startup_toggle_failed", msg)
                self.refresh_logs()
                return
        self._settings.start_with_windows = checked
        self._save_and_notify()
        self._logger.log("info", "startup_toggled", f"Start with Windows={checked}")
        self.refresh_logs()

    def refresh_logs(self) -> None:
        entries = self._logger.get_recent(limit=150)
        lines = [
            f"[{e['timestamp']}] [{e['level']}] {e['event']}: {e['details']}"
            for e in entries
        ]
        self._logs_view.setPlainText("\n".join(lines))

    def _clear_logs(self) -> None:
        self._logger.clear()
        self.refresh_logs()

    def closeEvent(self, event: QCloseEvent) -> None:
        if self._force_quit:
            event.accept()
            return
        event.ignore()
        self.hide()
