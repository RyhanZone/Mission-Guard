"""Phase 3 tests for global (read-only) and personal blocklists."""

from pathlib import Path

from missionguard.blocklist import (
    GlobalBlocklistStore,
    match_domain_against_rules,
    merge_effective_domains,
)
from missionguard.config import AppSettings, ConfigStore, DiagnosticLogger
from native_host.native_host import handle_message


def test_global_blocklist_loads_and_normalizes():
    store = GlobalBlocklistStore()
    assert store.metadata.count > 100
    assert store.metadata.license == "MIT"
    assert store.contains("pornhub.com") is True
    assert store.contains("PORNHUB.COM") is True
    assert store.contains("example.com") is False


def test_merge_and_subdomain_matching():
    global_domains = ["pornhub.com", "xvideos.com"]
    personal_domains = ["pornhub.com", "custom-distraction.org"]
    merged = merge_effective_domains(global_domains, personal_domains)
    assert merged == ["custom-distraction.org", "pornhub.com", "xvideos.com"]

    assert match_domain_against_rules("www.pornhub.com", merged) == "pornhub.com"
    assert match_domain_against_rules("sub.custom-distraction.org", merged) == "custom-distraction.org"
    assert match_domain_against_rules("notpornhub.com", merged) is None

    # Removing personal entry does not remove global protection
    personal_after_remove = []
    merged_after = merge_effective_domains(global_domains, personal_after_remove)
    assert "pornhub.com" in merged_after


def test_native_host_get_config_includes_global_and_personal(tmp_path: Path):
    store = ConfigStore(data_dir=tmp_path)
    store.save(AppSettings(enabled=True, blocked_domains=["my-personal-block.com"]))
    logger = DiagnosticLogger(data_dir=tmp_path)

    resp = handle_message({"type": "get_config"}, config_store=store, logger=logger)
    assert resp["ok"] is True
    assert "my-personal-block.com" in resp["personal_domains"]
    assert "pornhub.com" in resp["global_domains"]
    assert "my-personal-block.com" in resp["blocked_domains"]
    assert "pornhub.com" in resp["blocked_domains"]
    assert (tmp_path / "sync_status.json").is_file()
