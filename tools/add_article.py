#!/usr/bin/env python3
"""Add a DOI, PMID, URL, or title to the manual reading queue."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

try:
    from fetch_papers import DEFAULT_CONFIG, extract_doi, read_json
except ImportError:
    from tools.fetch_papers import DEFAULT_CONFIG, extract_doi, read_json


ROOT = Path(__file__).resolve().parents[1]


def manual_items_path(config_path: Path) -> Path:
    config = read_json(config_path)
    path = Path(config.get("manual_items", "data/manual_items.json"))
    return path if path.is_absolute() else ROOT / path


def infer_item(value: str) -> dict:
    value = value.strip()
    doi = extract_doi(value)
    if doi:
        return {"type": "doi", "value": doi}
    if value.isdigit():
        return {"type": "pmid", "value": value}
    if value.startswith(("http://", "https://")):
        return {"type": "url", "value": value}
    return {"type": "title", "value": value}


def add_item(value: str, config_path: Path = DEFAULT_CONFIG) -> dict:
    path = manual_items_path(config_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    items = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    item = infer_item(value)
    item["addedAt"] = datetime.now(timezone.utc).isoformat(timespec="seconds")

    key = (item["type"], item["value"].lower())
    existing = {(entry.get("type"), str(entry.get("value", "")).lower()) for entry in items}
    if key not in existing:
        items.append(item)
        path.write_text(json.dumps(items, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return item


def main() -> int:
    parser = argparse.ArgumentParser(description="Add an article to the reading-site manual queue.")
    parser.add_argument("value", help="DOI, PMID, URL, or title")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    args = parser.parse_args()

    item = add_item(args.value, args.config)
    print(f"Queued {item['type']}: {item['value']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
