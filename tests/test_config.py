"""Tests for MissionGuard configuration, domain normalization, and diagnostic logs."""

from pathlib import Path
import pytest

from missionguard.config import (
    AppSettings,
    ConfigStore,
    DiagnosticLogger,
    normalize_domain,
)


def test_normalize_domain_variants():
    assert normalize_domain("example.com") == "example.com"
    assert normalize_domain("  HTTPS://Sub.Example.COM/path?a=1#frag  ") == "sub.example.com"
    assert normalize_domain("*.example.org") == "example.org"
    assert normalize_domain("example.net:8080/test") == "example.net"


@pytest.mark.parametrize("bad", ["", "   ", "localhost", "not a domain", "http://", "-bad.com"])
def test_normalize_domain_invalid(bad: str):
    with pytest.raises(ValueError):
        normalize_domain(bad)


def test_config_store_roundtrip(tmp_path: Path):
    store = ConfigStore(data_dir=tmp_path)
    initial = store.load()
    assert initial.enabled is True
    assert initial.blocked_domains == []

    updated = AppSettings(
        video_path="C:/Videos/motivation.mp4",
        blocked_domains=["example.com", "test.org"],
        enabled=False,
        start_with_windows=True,
        extension_id="abcdefghijklmnopabcdefghijklmnop",
        cooldown_seconds=5,
    )
    store.save(updated)
    loaded = store.load()
    assert loaded == updated


def test_diagnostic_logger(tmp_path: Path):
    logger = DiagnosticLogger(data_dir=tmp_path)
    logger.log("info", "startup", "App started")
    logger.log("error", "video_missing", "File not found")

    rows = logger.get_recent(limit=10)
    assert len(rows) == 2
    assert rows[0]["event"] == "video_missing"
    assert rows[0]["level"] == "ERROR"
    assert rows[1]["event"] == "startup"

    logger.clear()
    assert logger.get_recent() == []
