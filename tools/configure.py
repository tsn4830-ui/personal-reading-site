#!/usr/bin/env python3
"""Generate config/sources.json from a personal reading profile."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PROFILE = ROOT / "config" / "profile.json"
DEFAULT_PRESETS = ROOT / "config" / "presets.json"
DEFAULT_OUTPUT = ROOT / "config" / "sources.json"


def read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def preset_queries(profile: dict[str, Any], presets: dict[str, Any]) -> list[dict[str, Any]]:
    queries: list[dict[str, Any]] = []
    for preset_name in profile.get("presets", []):
        preset = presets.get(preset_name)
        if not preset:
            continue
        queries.extend(preset.get("queries", []))
    queries.extend(profile.get("custom_pubmed_queries", []))
    return queries


def build_sources(profile: dict[str, Any], presets: dict[str, Any]) -> dict[str, Any]:
    demo_mode = profile.get("mode", "demo") == "demo"
    return {
        "keywords": profile.get("keywords", []),
        "rss_sources": profile.get("rss_sources", []) if demo_mode else profile.get("rss_sources", []),
        "pubmed_queries": [] if demo_mode else preset_queries(profile, presets),
        "zotero_collection": profile.get("zotero_collection", "Personal Reading"),
        "sfx_resolver": profile.get("sfx_resolver", ""),
        "unpaywall_email": profile.get("unpaywall_email", "you@example.com"),
        "enable_unpaywall_api": bool(profile.get("enable_unpaywall_api", False)),
        "unpaywall_cache": "samples/unpaywall-cache.json",
        "manual_items": "data/manual_items.json",
    }


def write_sources(profile_path: Path, presets_path: Path, output_path: Path) -> dict[str, Any]:
    profile = read_json(profile_path)
    presets = read_json(presets_path)
    sources = build_sources(profile, presets)
    output_path.write_text(json.dumps(sources, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return sources


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate reading-site sources.json from profile.json.")
    parser.add_argument("--profile", type=Path, default=DEFAULT_PROFILE)
    parser.add_argument("--presets", type=Path, default=DEFAULT_PRESETS)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    sources = write_sources(args.profile, args.presets, args.output)
    print(f"Wrote {len(sources.get('pubmed_queries', []))} PubMed queries to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
