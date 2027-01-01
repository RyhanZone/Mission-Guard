"""Phase 5 tests for the redesigned 7-page anime-inspired dark UI."""

import os
from pathlib import Path
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QEnterEvent
from PySide6.QtWidgets import QApplication

from missionguard.config import ConfigStore, DiagnosticLogger
from missionguard.settings_window import SettingsWindow
from missionguard.theme import AtmosphericCanvas


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


def test_redesigned_window_pages_and_global_readonly(qapp, tmp_path: Path):
    store = ConfigStore(data_dir=tmp_path)
    logger = DiagnosticLogger(data_dir=tmp_path)
    win = SettingsWindow(config_store=store, logger=logger)

    # Background Ronin image loads from stable asset path
    canvas = win.centralWidget()
    assert isinstance(canvas, AtmosphericCanvas)
    assert not canvas._source_pixmap.isNull()

    # All 7 navigation pages exist and switch cleanly
    assert len(win._nav_buttons) == 7
    assert win._pages.count() == 7
    for idx in range(7):
        win._switch_page(idx)
        assert win._pages.currentIndex() == idx

    # Hero toggle switch stays synced with protection enabled state
    assert win._dash_toggle_switch.isChecked() is True
    win._dash_toggle_switch.setChecked(False)
    assert store.load().enabled is False
    win._dash_toggle_switch.setChecked(True)
    assert store.load().enabled is True

    # Hover animations on nav buttons update hover progress cleanly without side effects
    win._nav_buttons[1]._on_anim_value(1.0)
    assert win._nav_buttons[1]._hover_progress == 1.0
    win._nav_buttons[1]._on_anim_value(0.0)
    assert win._nav_buttons[1]._hover_progress == 0.0

    # Global blocklist is populated and searchable
    assert win._global_list_widget.count() > 100
    win._global_search_input.setText("pornhub")
    assert win._global_list_widget.count() >= 1

    # Personal blocklist quick-add & filter
    win._dash_quick_domain.setText("distraction.example")
    win._quick_add_domain()
    assert store.load().blocked_domains == ["distraction.example"]
    win._personal_search_input.setText("nomatch")
    assert win._domains_list.count() == 0
    win._personal_search_input.setText("")
    assert win._domains_list.count() == 1

    win.set_force_quit(True)
    win.close()
