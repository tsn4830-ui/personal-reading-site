#!/usr/bin/env python3
"""Build the reading-site paper list from RSS-like sources.

The script is intentionally stdlib-only so it can run on a fresh Mac. Network
RSS URLs and local XML files use the same parser. Open Access and SFX checks are
stubbed as deterministic metadata flags for now; the output schema is ready for
real Unpaywall, Zotero, and SFX integrations.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlencode, quote_plus, urlparse
from urllib.request import Request, urlopen
from xml.etree import ElementTree


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG = ROOT / "config" / "sources.json"
DEFAULT_OUTPUT = ROOT / "data" / "papers.json"
DOI_RE = re.compile(r"\b10\.\d{4,9}/[-._;()/:A-Z0-9]+\b", re.I)
PUBMED_BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"


def read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def read_optional_json(path_value: str) -> dict[str, Any]:
    if not path_value:
        return {}
    path = Path(path_value)
    if not path.is_absolute():
        path = ROOT / path
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def read_source(url: str) -> bytes:
    parsed = urlparse(url)
    if parsed.scheme in {"http", "https"}:
        request = Request(url, headers={"User-Agent": "personal-reading-site/0.1"})
        with urlopen(request, timeout=20) as response:
            return response.read()

    source_path = Path(url)
    if not source_path.is_absolute():
        source_path = ROOT / source_path
    return source_path.read_bytes()


def text_of(parent: ElementTree.Element, name: str) -> str:
    child = parent.find(name)
    if child is None or child.text is None:
        return ""
    return " ".join(child.text.split())


def parse_date(value: str) -> str:
    if not value:
        return datetime.now(timezone.utc).date().isoformat()
    try:
        return parsedate_to_datetime(value).date().isoformat()
    except (TypeError, ValueError):
        return value[:10]


def stable_id(title: str, link: str) -> str:
    digest = hashlib.sha1(f"{title}|{link}".encode("utf-8")).hexdigest()[:12]
    return f"rss-{digest}"


def stable_pubmed_id(pmid: str) -> str:
    return f"pmid-{pmid}"


def stable_manual_id(kind: str, value: str) -> str:
    digest = hashlib.sha1(f"{kind}|{value}".encode("utf-8")).hexdigest()[:12]
    return f"manual-{digest}"


def extract_doi(*parts: str) -> str:
    joined = " ".join(parts)
    match = DOI_RE.search(joined)
    return normalize_doi(match.group(0).rstrip(".")) if match else ""


def normalize_doi(value: str) -> str:
    return value.strip().lower().removeprefix("doi:")


def score_item(title: str, summary: str, keywords: list[str]) -> tuple[int, str]:
    haystack = f"{title} {summary}".lower()
    hits = [keyword for keyword in keywords if keyword.lower() in haystack]
    score = min(98, 60 + len(hits) * 10)
    topic = " / ".join(hits[:3]) if hits else "待分類"
    return score, topic


def infer_oa(title: str, summary: str, link: str) -> bool:
    haystack = f"{title} {summary} {link}".lower()
    return any(marker in haystack for marker in ("open access", "pmc", "free full text"))


def best_oa_url(unpaywall_record: dict[str, Any]) -> str:
    location = unpaywall_record.get("best_oa_location") or {}
    return location.get("url_for_pdf") or location.get("url") or ""


def fetch_unpaywall_record(doi: str, email: str) -> dict[str, Any]:
    if not doi or not email or email == "you@example.com":
        return {}
    url = f"https://api.unpaywall.org/v2/{quote_plus(doi)}?email={quote_plus(email)}"
    request = Request(url, headers={"User-Agent": "personal-reading-site/0.1"})
    with urlopen(request, timeout=20) as response:
        return json.loads(response.read().decode("utf-8"))


def resolve_oa(doi: str, inferred_oa: bool, config: dict[str, Any], cache: dict[str, Any]) -> tuple[bool, str, str]:
    record = cache.get(normalize_doi(doi), {}) if doi else {}
    if not record and config.get("enable_unpaywall_api"):
        try:
            record = fetch_unpaywall_record(doi, config.get("unpaywall_email", ""))
        except Exception:
            record = {}

    if record:
        is_oa = bool(record.get("is_oa"))
        return is_oa, best_oa_url(record), f"Unpaywall: {record.get('oa_status', 'unknown')}"

    if inferred_oa:
        return True, "", "RSS text mentions open access"
    return False, "", ""


def build_sfx_url(resolver: str, title: str, doi: str) -> str:
    if not resolver:
        return ""
    if doi:
        return f"{resolver}?sid=reading-site&id=doi:{quote_plus(doi)}"
    return f"{resolver}?sid=reading-site&title={quote_plus(title)}"


def item_to_paper(
    item: ElementTree.Element,
    source_name: str,
    config: dict[str, Any],
    unpaywall_cache: dict[str, Any],
) -> dict[str, Any]:
    title = text_of(item, "title")
    link = text_of(item, "link")
    summary = text_of(item, "description")
    pub_date = parse_date(text_of(item, "pubDate"))
    doi = extract_doi(title, summary, link)
    score, topic = score_item(title, summary, config.get("keywords", []))
    oa, full_text_url, oa_evidence = resolve_oa(doi, infer_oa(title, summary, link), config, unpaywall_cache)
    sfx_url = build_sfx_url(config.get("sfx_resolver", ""), title, doi)

    return {
        "id": stable_id(title, link),
        "source": f"RSS: {source_name}",
        "title": title,
        "journal": source_name,
        "year": int(pub_date[:4]) if pub_date[:4].isdigit() else datetime.now().year,
        "published": pub_date,
        "topic": topic,
        "score": score,
        "oa": oa,
        "sfx": False,
        "sfxUrl": sfx_url,
        "fullTextUrl": full_text_url,
        "oaEvidence": oa_evidence,
        "doi": doi,
        "url": link,
        "zotero": False,
        "summary": summary or "RSS 未提供摘要，建議先用 DOI 或 PubMed 補 metadata。",
        "take": "先看研究設計、族群、主要終點與是否能轉成門診或病房的行動。"
    }


def pubmed_url(path: str, params: dict[str, Any]) -> str:
    query = urlencode({key: value for key, value in params.items() if value not in ("", None)})
    return f"{PUBMED_BASE}/{path}?{query}"


def read_json_url(url: str) -> dict[str, Any]:
    request = Request(url, headers={"User-Agent": "personal-reading-site/0.1"})
    with urlopen(request, timeout=20) as response:
        return json.loads(response.read().decode("utf-8"))


def read_xml_url(url: str) -> ElementTree.Element:
    request = Request(url, headers={"User-Agent": "personal-reading-site/0.1"})
    with urlopen(request, timeout=20) as response:
        return ElementTree.fromstring(response.read())


def fetch_pubmed_ids(query: str, max_results: int) -> list[str]:
    url = pubmed_url("esearch.fcgi", {
        "db": "pubmed",
        "term": query,
        "retmode": "json",
        "retmax": max_results,
        "sort": "pub date",
    })
    payload = read_json_url(url)
    return payload.get("esearchresult", {}).get("idlist", [])


def fetch_pubmed_summaries(pmids: list[str]) -> list[dict[str, Any]]:
    if not pmids:
        return []
    url = pubmed_url("esummary.fcgi", {
        "db": "pubmed",
        "id": ",".join(pmids),
        "retmode": "json",
    })
    payload = read_json_url(url)
    result = payload.get("result", {})
    return [result[pmid] for pmid in result.get("uids", []) if pmid in result]


def abstract_text_from_article(article: ElementTree.Element) -> str:
    parts: list[str] = []
    for abstract_text in article.findall(".//Abstract/AbstractText"):
        label = abstract_text.attrib.get("Label")
        text = " ".join("".join(abstract_text.itertext()).split())
        if not text:
            continue
        parts.append(f"{label}: {text}" if label else text)
    return " ".join(parts)


def fetch_pubmed_abstracts(pmids: list[str]) -> dict[str, str]:
    if not pmids:
        return {}
    url = pubmed_url("efetch.fcgi", {
        "db": "pubmed",
        "id": ",".join(pmids),
        "retmode": "xml",
    })
    root = read_xml_url(url)
    abstracts: dict[str, str] = {}
    for article in root.findall(".//PubmedArticle"):
        pmid = text_of(article, ".//PMID")
        abstract = abstract_text_from_article(article)
        if pmid and abstract:
            abstracts[pmid] = abstract
    return abstracts


def article_ids(summary: dict[str, Any]) -> dict[str, str]:
    ids: dict[str, str] = {}
    for item in summary.get("articleids", []):
        id_type = item.get("idtype")
        value = item.get("value")
        if id_type and value:
            ids[id_type.lower()] = value
    return ids


def pubmed_summary_to_paper(
    summary: dict[str, Any],
    source_name: str,
    config: dict[str, Any],
    unpaywall_cache: dict[str, Any],
    abstract: str = "",
) -> dict[str, Any]:
    pmid = str(summary.get("uid", ""))
    ids = article_ids(summary)
    doi = normalize_doi(ids.get("doi", ""))
    title = " ".join(str(summary.get("title", "")).split())
    journal = summary.get("fulljournalname") or summary.get("source") or source_name
    pub_date = parse_date(summary.get("pubdate", ""))
    url = f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/" if pmid else ""
    score, topic = score_item(title, f"{journal} {abstract}", config.get("keywords", []))
    oa, full_text_url, oa_evidence = resolve_oa(doi, False, config, unpaywall_cache)
    sfx_url = build_sfx_url(config.get("sfx_resolver", ""), title, doi)

    return {
        "id": stable_pubmed_id(pmid),
        "source": f"PubMed: {source_name}",
        "title": title,
        "journal": journal,
        "year": int(pub_date[:4]) if pub_date[:4].isdigit() else datetime.now().year,
        "published": pub_date,
        "topic": topic,
        "score": score,
        "oa": oa,
        "sfx": False,
        "sfxUrl": sfx_url,
        "fullTextUrl": full_text_url,
        "oaEvidence": oa_evidence,
        "doi": doi,
        "pmid": pmid,
        "url": url,
        "zotero": False,
        "summary": abstract or "PubMed ESummary 不含摘要；可用 PMID 或 DOI 後續補齊 abstract。",
        "take": "先讀 abstract，確認研究設計、族群、主要終點與臨床可行性。"
    }


def fetch_pubmed_query(
    source: dict[str, Any],
    config: dict[str, Any],
    unpaywall_cache: dict[str, Any],
) -> list[dict[str, Any]]:
    pmids = fetch_pubmed_ids(source["query"], int(source.get("max_results", 20)))
    summaries = fetch_pubmed_summaries(pmids)
    abstracts = fetch_pubmed_abstracts(pmids) if source.get("include_abstracts", True) else {}
    return [
        pubmed_summary_to_paper(summary, source["name"], config, unpaywall_cache, abstracts.get(str(summary.get("uid", "")), ""))
        for summary in summaries
    ]


def fallback_manual_paper(item: dict[str, Any], config: dict[str, Any], unpaywall_cache: dict[str, Any]) -> dict[str, Any]:
    kind = item.get("type", "title")
    value = str(item.get("value", "")).strip()
    doi = normalize_doi(value) if kind == "doi" else extract_doi(value)
    url = value if kind == "url" else ""
    title = {
        "doi": f"待整理 DOI: {doi}",
        "pmid": f"待整理 PMID: {value}",
        "url": f"待整理文章: {value}",
    }.get(kind, value)
    oa, full_text_url, oa_evidence = resolve_oa(doi, infer_oa(title, "", url), config, unpaywall_cache)
    sfx_url = build_sfx_url(config.get("sfx_resolver", ""), title, doi)

    return {
        "id": stable_manual_id(kind, value),
        "source": "手動佇列",
        "title": title,
        "journal": "待補 metadata",
        "year": datetime.now().year,
        "published": item.get("addedAt", "")[:10] or datetime.now(timezone.utc).date().isoformat(),
        "topic": "待分類",
        "score": 78,
        "oa": oa,
        "sfx": False,
        "sfxUrl": sfx_url,
        "fullTextUrl": full_text_url,
        "oaEvidence": oa_evidence,
        "doi": doi,
        "pmid": value if kind == "pmid" else "",
        "url": url,
        "zotero": False,
        "summary": "手動加入待讀。若提供 DOI 或 PMID，daily update 會嘗試用 PubMed 補 metadata。",
        "take": "先確認這篇是否符合目前關鍵字；若值得讀，再補上正式書目資料。"
    }


def manual_item_to_paper(item: dict[str, Any], config: dict[str, Any], unpaywall_cache: dict[str, Any]) -> dict[str, Any]:
    kind = item.get("type")
    value = str(item.get("value", "")).strip()
    try:
        if kind == "pmid" and value.isdigit():
            summaries = fetch_pubmed_summaries([value])
            abstracts = fetch_pubmed_abstracts([value])
            if summaries:
                return pubmed_summary_to_paper(summaries[0], "Manual queue", config, unpaywall_cache, abstracts.get(value, ""))
        if kind == "doi" and value:
            pmids = fetch_pubmed_ids(f"{value}[doi]", 1)
            summaries = fetch_pubmed_summaries(pmids)
            abstracts = fetch_pubmed_abstracts(pmids)
            if summaries:
                pmid = str(summaries[0].get("uid", ""))
                return pubmed_summary_to_paper(summaries[0], "Manual queue", config, unpaywall_cache, abstracts.get(pmid, ""))
    except Exception:
        return fallback_manual_paper(item, config, unpaywall_cache)
    return fallback_manual_paper(item, config, unpaywall_cache)


def read_manual_papers(config: dict[str, Any], unpaywall_cache: dict[str, Any]) -> list[dict[str, Any]]:
    manual_items = read_optional_json(config.get("manual_items", ""))
    if isinstance(manual_items, dict):
        manual_items = manual_items.get("items", [])
    if not isinstance(manual_items, list):
        return []
    return [
        manual_item_to_paper(item, config, unpaywall_cache)
        for item in manual_items
        if isinstance(item, dict) and str(item.get("value", "")).strip()
    ]


def parse_rss(
    payload: bytes,
    source_name: str,
    config: dict[str, Any],
    unpaywall_cache: dict[str, Any],
) -> list[dict[str, Any]]:
    root = ElementTree.fromstring(payload)
    items = root.findall("./channel/item") or root.findall(".//item")
    return [item_to_paper(item, source_name, config, unpaywall_cache) for item in items if text_of(item, "title")]


def dedupe(papers: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen: set[str] = set()
    result: list[dict[str, Any]] = []
    for paper in sorted(papers, key=lambda item: (item.get("published", ""), item.get("score", 0)), reverse=True):
        key = paper.get("doi") or paper.get("url") or paper["title"].lower()
        if key in seen:
            continue
        seen.add(key)
        result.append(paper)
    return result


def build(config_path: Path, output_path: Path) -> list[dict[str, Any]]:
    config = read_json(config_path)
    unpaywall_cache = read_optional_json(config.get("unpaywall_cache", ""))
    papers: list[dict[str, Any]] = []
    errors: list[str] = []

    for source in config.get("rss_sources", []):
        try:
            payload = read_source(source["url"])
            papers.extend(parse_rss(payload, source["name"], config, unpaywall_cache))
        except Exception as exc:  # noqa: BLE001 - keep source failures visible but non-fatal.
            errors.append(f"{source.get('name', source.get('url'))}: {exc}")

    for source in config.get("pubmed_queries", []):
        try:
            papers.extend(fetch_pubmed_query(source, config, unpaywall_cache))
        except Exception as exc:  # noqa: BLE001 - source failures should not block other sources.
            errors.append(f"{source.get('name', source.get('query'))}: {exc}")

    try:
        papers.extend(read_manual_papers(config, unpaywall_cache))
    except Exception as exc:  # noqa: BLE001 - malformed manual queue should be visible.
        errors.append(f"manual_items: {exc}")

    output = {
        "generatedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "papers": dedupe(papers),
        "errors": errors
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return output["papers"]


def main() -> int:
    parser = argparse.ArgumentParser(description="Build personal reading-site paper data.")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    papers = build(args.config, args.output)
    print(f"Wrote {len(papers)} papers to {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
