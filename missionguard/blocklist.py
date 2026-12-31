"""Global (read-only) and Personal blocklist management for MissionGuard."""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from missionguard.config import normalize_domain


def _default_global_blocklist_path() -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS) / "missionguard" / "data" / "global_blocklist.json"
    return Path(__file__).resolve().parent / "data" / "global_blocklist.json"


@dataclass(frozen=True)
class GlobalBlocklistMetadata:
    name: str
    source: str
    source_url: str
    license: str
    updated_at: str
    update_method: str
    disclaimer: str
    count: int


class GlobalBlocklistStore:
    """Loads the read-only built-in adult-domain dataset from application resources."""

    def __init__(self, dataset_path: Path | None = None) -> None:
        self.dataset_path = dataset_path or _default_global_blocklist_path()
        self._metadata: GlobalBlocklistMetadata | None = None
        self._domains: tuple[str, ...] = ()
        self._domain_set: frozenset[str] = frozenset()
        self._load()

    def _load(self) -> None:
        if not self.dataset_path.is_file():
            self._metadata = GlobalBlocklistMetadata(
                name="MissionGuard Built-in Blocklist",
                source="Dataset file missing",
                source_url="",
                license="",
                updated_at="",
                update_method="",
                disclaimer="Built-in global blocklist file was not found.",
                count=0,
            )
            self._domains = ()
            self._domain_set = frozenset()
            return

        raw = json.loads(self.dataset_path.read_text(encoding="utf-8"))
        normalized: list[str] = []
        seen: set[str] = set()
        for entry in raw.get("domains", []):
            if not isinstance(entry, str):
                continue
            try:
                domain = normalize_domain(entry)
            except ValueError:
                continue
            if domain not in seen:
                seen.add(domain)
                normalized.append(domain)

        normalized.sort()
        self._domains = tuple(normalized)
        self._domain_set = frozenset(normalized)
        self._metadata = GlobalBlocklistMetadata(
            name=str(raw.get("name", "MissionGuard Built-in Blocklist")),
            source=str(raw.get("source", "")),
            source_url=str(raw.get("source_url", "")),
            license=str(raw.get("license", "")),
            updated_at=str(raw.get("updated_at", "")),
            update_method=str(raw.get("update_method", "")),
            disclaimer=str(raw.get("disclaimer", "")),
            count=len(self._domains),
        )

    @property
    def metadata(self) -> GlobalBlocklistMetadata:
        assert self._metadata is not None
        return self._metadata

    @property
    def domains(self) -> tuple[str, ...]:
        return self._domains

    def contains(self, domain: str) -> bool:
        try:
            norm = normalize_domain(domain)
        except ValueError:
            return False
        return norm in self._domain_set

    def search(self, query: str = "") -> list[str]:
        q = query.strip().lower()
        if not q:
            return list(self._domains)
        return [d for d in self._domains if q in d]


def merge_effective_domains(
    global_domains: Iterable[str],
    personal_domains: Iterable[str],
) -> list[str]:
    """Return a sorted, deduplicated list of all active domains (global + personal)."""
    merged: set[str] = set()
    for item in (*global_domains, *personal_domains):
        try:
            merged.add(normalize_domain(item))
        except ValueError:
            continue
    return sorted(merged)


def match_domain_against_rules(hostname: str, rules: Iterable[str]) -> str | None:
    """Return the matching rule if hostname equals or is a subdomain of a rule."""
    host = hostname.strip().lower().rstrip(".")
    if not host:
        return None
    rule_set = {r.strip().lower() for r in rules if r and r.strip()}
    parts = host.split(".")
    for idx in range(len(parts) - 1):
        candidate = ".".join(parts[idx:])
        if candidate in rule_set:
            return candidate
    return None
