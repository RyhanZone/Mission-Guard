"""Phase 5 tests for the redesigned 7-page anime-inspired dark UI."""

import os
from pathlib import Path
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from missionguard.config import ConfigStore, DiagnosticLogger
from missionguard.settings_window import SettingsWindow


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

    # All 7 navigation pages exist and switch cleanly
    assert len(win._nav_buttons) == 7
    assert win._pages.count() == 7
    for idx in range(7):
        win._switch_page(idx)
        assert win._pages.currentIndex() == idx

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
