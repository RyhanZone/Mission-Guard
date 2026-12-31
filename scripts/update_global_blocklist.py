"""Developer/administrator tool to update missionguard/data/global_blocklist.json.

Accepts a plain-text domain list or hosts file (one domain or '0.0.0.0 domain' per line),
normalizes and deduplicates domains, and writes global_blocklist.json without touching
personal user settings.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from missionguard.config import normalize_domain

TARGET_JSON = PROJECT_ROOT / "missionguard" / "data" / "global_blocklist.json"


def parse_domains_from_file(source_path: Path) -> list[str]:
    seen: set[str] = set()
    domains: list[str] = []
    for raw_line in source_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = raw_line.split("#", 1)[0].strip()
        if not line:
            continue
        parts = line.split()
        candidate = parts[-1] if len(parts) >= 2 and parts[0] in ("0.0.0.0", "127.0.0.1") else parts[0]
        if candidate in ("localhost", "localhost.localdomain", "broadcasthost"):
            continue
        try:
            norm = normalize_domain(candidate)
        except ValueError:
            continue
        if norm not in seen:
            seen.add(norm)
            domains.append(norm)
    domains.sort()
    return domains


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Update MissionGuard built-in global_blocklist.json from a domain/hosts file."
    )
    parser.add_argument("input_file", type=Path, help="Path to hosts or domain list file")
    parser.add_argument("--source", default="Curated hosts/domain list", help="Dataset source description")
    parser.add_argument("--license", default="MIT", help="Dataset license")
    args = parser.parse_args()

    domains = parse_domains_from_file(args.input_file)
    if not domains:
        print("Error: No valid domains found in input file.", file=sys.stderr)
        return 1

    existing = json.loads(TARGET_JSON.read_text(encoding="utf-8")) if TARGET_JSON.exists() else {}
    existing["domains"] = domains
    existing["updated_at"] = date.today().isoformat()
    existing["source"] = args.source
    existing["license"] = args.license

    TARGET_JSON.write_text(json.dumps(existing, indent=2) + "\n", encoding="utf-8")
    print(f"Updated {TARGET_JSON} with {len(domains)} normalized domains.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
