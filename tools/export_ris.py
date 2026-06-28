#!/usr/bin/env python3
"""Export the current paper list as RIS for Zotero import."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT = ROOT / "data" / "papers.json"
DEFAULT_OUTPUT = ROOT / "data" / "papers.ris"


def clean(value: object) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()


def paper_to_ris(paper: dict) -> str:
    lines = ["TY  - JOUR"]
    fields = [
        ("TI", paper.get("title")),
        ("JO", paper.get("journal")),
        ("PY", paper.get("year")),
        ("DO", paper.get("doi")),
        ("UR", paper.get("url")),
        ("AB", paper.get("summary")),
        ("KW", paper.get("topic")),
    ]
    if paper.get("fullTextUrl"):
        fields.append(("L2", paper.get("fullTextUrl")))
    if paper.get("sfxUrl"):
        fields.append(("N1", f"SFX: {paper.get('sfxUrl')}"))

    for tag, value in fields:
        value = clean(value)
        if value:
            lines.append(f"{tag}  - {value}")
    lines.append("ER  -")
    return "\n".join(lines)


def export_ris(input_path: Path, output_path: Path, only_interesting: bool = False) -> int:
    payload = json.loads(input_path.read_text(encoding="utf-8"))
    papers = payload.get("papers", [])
    if only_interesting:
        papers = [paper for paper in papers if paper.get("score", 0) >= 80 or paper.get("oa")]
    output_path.write_text("\n\n".join(paper_to_ris(paper) for paper in papers) + "\n", encoding="utf-8")
    return len(papers)


def main() -> int:
    parser = argparse.ArgumentParser(description="Export reading-site papers as RIS for Zotero.")
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--only-interesting", action="store_true")
    args = parser.parse_args()

    count = export_ris(args.input, args.output, args.only_interesting)
    print(f"Wrote {count} RIS records to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
