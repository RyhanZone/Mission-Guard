"""Local configuration, domain validation, and SQLite diagnostic logging."""

from __future__ import annotations

import json
import os
import re
import sqlite3
from contextlib import closing
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

_DOMAIN_RE = re.compile(
    r"^(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$"
)


def get_data_dir() -> Path:
    """Return the local data directory for MissionGuard settings and logs."""
    override = os.environ.get("MISSIONGUARD_DATA_DIR")
    if override:
        path = Path(override)
    else:
        local_app_data = os.environ.get("LOCALAPPDATA")
        if local_app_data:
            path = Path(local_app_data) / "MissionGuard"
        else:
            path = Path.home() / "AppData" / "Local" / "MissionGuard"
    path.mkdir(parents=True, exist_ok=True)
    return path


def normalize_domain(raw: str) -> str:
    """Normalize and validate a user-entered domain rule.

    Accepts bare domains (e.g. 'example.com') or URLs (e.g. 'https://example.com/page')
    and returns a lowercase hostname. Raises ValueError if invalid.
    """
    text = raw.strip().lower()
    if not text:
        raise ValueError("Domain cannot be empty.")

    if "://" in text:
        parsed = urlparse(text)
        host = parsed.hostname or ""
    else:
        # Strip any path/query/fragment or port if pasted without scheme
        host = text.split("/", 1)[0].split("?", 1)[0].split("#", 1)[0]
        if ":" in host:
            host = host.split(":", 1)[0]

    host = host.strip(".")
    if host.startswith("*."):
        host = host[2:]

    if not _DOMAIN_RE.match(host):
        raise ValueError(f"Invalid domain format: {raw!r}")
    return host


@dataclass
class AppSettings:
    """Persistent application settings stored locally in settings.json."""

    video_path: str = ""
    blocked_domains: list[str] = field(default_factory=list)
    enabled: bool = True
    start_with_windows: bool = False
    extension_id: str = ""
    cooldown_seconds: int = 3

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AppSettings":
        domains_raw = data.get("blocked_domains", [])
        domains: list[str] = []
        if isinstance(domains_raw, list):
            for item in domains_raw:
                if isinstance(item, str):
                    try:
                        norm = normalize_domain(item)
                        if norm not in domains:
                            domains.append(norm)
                    except ValueError:
                        continue

        cooldown = data.get("cooldown_seconds", 3)
        try:
            cooldown_int = max(0, int(cooldown))
        except (TypeError, ValueError):
            cooldown_int = 3

        return cls(
            video_path=str(data.get("video_path", "") or ""),
            blocked_domains=domains,
            enabled=bool(data.get("enabled", True)),
            start_with_windows=bool(data.get("start_with_windows", False)),
            extension_id=str(data.get("extension_id", "") or "").strip(),
            cooldown_seconds=cooldown_int,
        )


class ConfigStore:
    """Reads and writes AppSettings to settings.json."""

    def __init__(self, data_dir: Path | None = None) -> None:
        self.data_dir = data_dir or get_data_dir()
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.settings_path = self.data_dir / "settings.json"

    def load(self) -> AppSettings:
        if not self.settings_path.exists():
            settings = AppSettings()
            self.save(settings)
            return settings
        try:
            raw = json.loads(self.settings_path.read_text(encoding="utf-8"))
            if not isinstance(raw, dict):
                return AppSettings()
            return AppSettings.from_dict(raw)
        except (OSError, json.JSONDecodeError):
            return AppSettings()

    def save(self, settings: AppSettings) -> None:
        payload = json.dumps(asdict(settings), indent=2, ensure_ascii=False)
        tmp_path = self.settings_path.with_suffix(".tmp")
        tmp_path.write_text(payload, encoding="utf-8")
        tmp_path.replace(self.settings_path)


class DiagnosticLogger:
    """Local SQLite-backed diagnostic log store."""

    def __init__(self, data_dir: Path | None = None) -> None:
        self.data_dir = data_dir or get_data_dir()
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.db_path = self.data_dir / "missionguard.db"
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=1.0)
        conn.execute("PRAGMA journal_mode=WAL")
        return conn

    def _init_db(self) -> None:
        with closing(self._connect()) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS diagnostic_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    level TEXT NOT NULL,
                    event TEXT NOT NULL,
                    details TEXT NOT NULL
                )
                """
            )
            conn.commit()

    def log(self, level: str, event: str, details: str = "") -> None:
        ts = datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M:%S")
        with closing(self._connect()) as conn:
            conn.execute(
                "INSERT INTO diagnostic_logs (timestamp, level, event, details) VALUES (?, ?, ?, ?)",
                (ts, level.upper(), event, details),
            )
            # Keep the log table bounded for long-term personal use
            conn.execute(
                """
                DELETE FROM diagnostic_logs
                WHERE id NOT IN (
                    SELECT id FROM diagnostic_logs ORDER BY id DESC LIMIT 1000
                )
                """
            )
            conn.commit()

    def get_recent(self, limit: int = 200) -> list[dict[str, str]]:
        with closing(self._connect()) as conn:
            rows = conn.execute(
                "SELECT timestamp, level, event, details FROM diagnostic_logs ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [
            {
                "timestamp": r[0],
                "level": r[1],
                "event": r[2],
                "details": r[3],
            }
            for r in rows
        ]

    def clear(self) -> None:
        with closing(self._connect()) as conn:
            conn.execute("DELETE FROM diagnostic_logs")
            conn.commit()
