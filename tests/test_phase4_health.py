"""Phase 4 tests for integration health inspection."""

import json
import time
from pathlib import Path

from missionguard.config import AppSettings
from missionguard.health import inspect_integration_health


def test_health_reports_connected_when_sync_recent(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(
        "missionguard.health.inspect_native_host_registration",
        lambda: (True, True, "a" * 32, ""),
    )
    (tmp_path / "sync_status.json").write_text(
        json.dumps(
            {
                "last_sync_at": "2026-12-31 21:00:00",
                "last_sync_epoch": time.time(),
                "ok": True,
                "error": "",
            }
        ),
        encoding="utf-8",
    )

    health = inspect_integration_health(
        data_dir=tmp_path,
        settings=AppSettings(enabled=True, blocked_domains=["example.com"]),
    )
    assert health.native_host_registered is True
    assert health.native_host_manifest_valid is True
    assert health.extension_connected is True
    assert health.extension_status_label == "Connected"
    assert health.personal_count == 1
    assert health.global_count > 100


def test_health_reports_disconnected_when_unregistered(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(
        "missionguard.health.inspect_native_host_registration",
        lambda: (False, False, "", "Not registered"),
    )
    health = inspect_integration_health(
        data_dir=tmp_path,
        settings=AppSettings(enabled=True),
    )
    assert health.native_host_registered is False
    assert health.extension_connected is False
    assert health.extension_status_label == "Disconnected"
    assert "chrome://extensions" in health.recovery_hint
