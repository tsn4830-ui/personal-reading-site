#!/usr/bin/env python3
"""Read and update the personal reading-site profile."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

try:
    from configure import DEFAULT_OUTPUT, DEFAULT_PRESETS, DEFAULT_PROFILE, write_sources
except ImportError:
    from tools.configure import DEFAULT_OUTPUT, DEFAULT_PRESETS, DEFAULT_PROFILE, write_sources


def read_profile(path: Path = DEFAULT_PROFILE) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def write_profile(profile: dict[str, Any], path: Path = DEFAULT_PROFILE) -> dict[str, Any]:
    path.write_text(json.dumps(profile, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return profile


def normalize_keywords(value: Any) -> list[str]:
    if isinstance(value, str):
        return [item.strip() for item in value.splitlines() if item.strip()]
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    return []


def update_profile_settings(
    updates: dict[str, Any],
    profile_path: Path = DEFAULT_PROFILE,
    presets_path: Path = DEFAULT_PRESETS,
    sources_path: Path = DEFAULT_OUTPUT,
) -> dict[str, Any]:
    profile = read_profile(profile_path)

    if "keywords" in updates:
        profile["keywords"] = normalize_keywords(updates["keywords"])
    if "zotero_collection" in updates:
        profile["zotero_collection"] = str(updates["zotero_collection"]).strip()
    if "sfx_resolver" in updates:
        profile["sfx_resolver"] = str(updates["sfx_resolver"]).strip()
    if "unpaywall_email" in updates:
        profile["unpaywall_email"] = str(updates["unpaywall_email"]).strip()
    if "enable_unpaywall_api" in updates:
        profile["enable_unpaywall_api"] = bool(updates["enable_unpaywall_api"])
    if "mode" in updates and updates["mode"] in {"demo", "live"}:
        profile["mode"] = updates["mode"]

    write_profile(profile, profile_path)
    sources = write_sources(profile_path, presets_path, sources_path)
    return {"profile": profile, "sources": sources}
