import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from xml.etree import ElementTree

from tools import add_article, configure, export_ris, fetch_papers, profile


ROOT = Path(__file__).resolve().parents[1]


class FetchPapersTest(unittest.TestCase):
    def test_configure_demo_mode_keeps_pubmed_queries_disabled(self):
        profile = {
            "mode": "demo",
            "keywords": ["heart failure"],
            "presets": ["cardiorenal_metabolic"],
            "rss_sources": [{"name": "Sample", "url": "samples/sample-rss.xml"}],
        }
        presets = {
            "cardiorenal_metabolic": {
                "queries": [{"name": "HF", "query": "heart failure", "max_results": 1}]
            }
        }

        sources = configure.build_sources(profile, presets)

        self.assertEqual(sources["pubmed_queries"], [])
        self.assertEqual(len(sources["rss_sources"]), 1)

    def test_configure_live_mode_expands_presets(self):
        profile = {
            "mode": "live",
            "keywords": ["heart failure"],
            "presets": ["cardiorenal_metabolic"],
            "custom_pubmed_queries": [{"name": "Custom", "query": "diabetes", "max_results": 5}],
            "rss_sources": [],
        }
        presets = {
            "cardiorenal_metabolic": {
                "queries": [{"name": "HF", "query": "heart failure", "max_results": 1}]
            }
        }

        sources = configure.build_sources(profile, presets)

        self.assertEqual([item["name"] for item in sources["pubmed_queries"]], ["HF", "Custom"])
        self.assertEqual(sources["keywords"], ["heart failure"])

    def test_profile_update_preserves_fields_and_rewrites_sources(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            profile_path = Path(tmpdir) / "profile.json"
            presets_path = Path(tmpdir) / "presets.json"
            sources_path = Path(tmpdir) / "sources.json"
            profile_path.write_text(json.dumps({
                "mode": "demo",
                "keywords": ["old"],
                "presets": ["cardiorenal_metabolic"],
                "rss_sources": [{"name": "Sample", "url": "samples/sample-rss.xml"}],
                "zotero_collection": "Old Collection",
                "sfx_resolver": "https://old.example/sfx",
                "unpaywall_email": "you@example.com",
                "enable_unpaywall_api": False,
            }), encoding="utf-8")
            presets_path.write_text(json.dumps({
                "cardiorenal_metabolic": {
                    "queries": [{"name": "HF", "query": "heart failure", "max_results": 1}]
                }
            }), encoding="utf-8")

            result = profile.update_profile_settings({
                "keywords": "heart failure\nCKD",
                "zotero_collection": "New Collection",
                "sfx_resolver": "https://new.example/sfx",
            }, profile_path, presets_path, sources_path)

        self.assertEqual(result["profile"]["keywords"], ["heart failure", "CKD"])
        self.assertEqual(result["profile"]["zotero_collection"], "New Collection")
        self.assertEqual(result["sources"]["sfx_resolver"], "https://new.example/sfx")
        self.assertEqual(result["sources"]["pubmed_queries"], [])

    def test_sample_feed_builds_expected_schema(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            output = Path(tmpdir) / "papers.json"
            papers = fetch_papers.build(ROOT / "config" / "sources.json", output)
            payload = json.loads(output.read_text(encoding="utf-8"))

        self.assertEqual(len(papers), 3)
        self.assertEqual(len(payload["errors"]), 0)
        self.assertTrue(all(paper["id"].startswith("rss-") for paper in papers))
        self.assertTrue(all("title" in paper and "sfxUrl" in paper for paper in papers))

    def test_unpaywall_cache_marks_full_text(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            output = Path(tmpdir) / "papers.json"
            papers = fetch_papers.build(ROOT / "config" / "sources.json", output)

        paper = next(item for item in papers if item["doi"] == "10.1000/sglt2i-hf-discharge")
        self.assertTrue(paper["oa"])
        self.assertEqual(paper["fullTextUrl"], "https://example.org/fulltext/sglt2i-hf-discharge.pdf")
        self.assertEqual(paper["oaEvidence"], "Unpaywall: green")

    def test_ris_export_contains_zotero_fields(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            json_output = Path(tmpdir) / "papers.json"
            ris_output = Path(tmpdir) / "papers.ris"
            fetch_papers.build(ROOT / "config" / "sources.json", json_output)
            count = export_ris.export_ris(json_output, ris_output, only_interesting=True)
            ris = ris_output.read_text(encoding="utf-8")

        self.assertGreaterEqual(count, 2)
        self.assertIn("TY  - JOUR", ris)
        self.assertIn("DO  - 10.1000/sglt2i-hf-discharge", ris)
        self.assertIn("L2  - https://example.org/fulltext/sglt2i-hf-discharge.pdf", ris)
        self.assertIn("ER  -", ris)

    def test_pubmed_query_source_maps_summary_to_paper(self):
        config = {
            "keywords": ["heart failure"],
            "sfx_resolver": "https://sfx.example.edu/sfx_local",
            "pubmed_queries": [
                {"name": "HF query", "query": "heart failure", "max_results": 1}
            ],
        }

        def fake_json_url(url):
            if "esearch.fcgi" in url:
                return {"esearchresult": {"idlist": ["12345"]}}
            return {
                "result": {
                    "uids": ["12345"],
                    "12345": {
                        "uid": "12345",
                        "title": "Heart failure treatment update",
                        "fulljournalname": "Example Journal",
                        "pubdate": "2026 Jun 27",
                        "articleids": [
                            {"idtype": "doi", "value": "10.1000/example-hf"}
                        ],
                    },
                }
            }

        fake_xml = ElementTree.fromstring(
            """
            <PubmedArticleSet>
              <PubmedArticle>
                <MedlineCitation>
                  <PMID>12345</PMID>
                  <Article>
                    <Abstract>
                      <AbstractText>Heart failure abstract.</AbstractText>
                    </Abstract>
                  </Article>
                </MedlineCitation>
              </PubmedArticle>
            </PubmedArticleSet>
            """
        )

        with patch.object(fetch_papers, "read_json_url", side_effect=fake_json_url), patch.object(fetch_papers, "read_xml_url", return_value=fake_xml):
            papers = fetch_papers.fetch_pubmed_query(config["pubmed_queries"][0], config, {})

        self.assertEqual(len(papers), 1)
        self.assertEqual(papers[0]["id"], "pmid-12345")
        self.assertEqual(papers[0]["pmid"], "12345")
        self.assertEqual(papers[0]["doi"], "10.1000/example-hf")
        self.assertEqual(papers[0]["source"], "PubMed: HF query")
        self.assertEqual(papers[0]["summary"], "Heart failure abstract.")
        self.assertIn("pubmed.ncbi.nlm.nih.gov/12345", papers[0]["url"])

    def test_pubmed_abstract_parser_handles_labeled_sections(self):
        root = ElementTree.fromstring(
            """
            <PubmedArticleSet>
              <PubmedArticle>
                <MedlineCitation>
                  <PMID>12345</PMID>
                  <Article>
                    <Abstract>
                      <AbstractText Label="BACKGROUND">Why this matters.</AbstractText>
                      <AbstractText Label="RESULTS">What changed.</AbstractText>
                    </Abstract>
                  </Article>
                </MedlineCitation>
              </PubmedArticle>
            </PubmedArticleSet>
            """
        )

        article = root.find(".//PubmedArticle")
        self.assertEqual(
            fetch_papers.abstract_text_from_article(article),
            "BACKGROUND: Why this matters. RESULTS: What changed.",
        )

    def test_manual_queue_falls_back_to_doi_item_without_network(self):
        item = {"type": "doi", "value": "10.1000/example-hf", "addedAt": "2026-06-27T00:00:00+00:00"}
        config = {"sfx_resolver": "https://sfx.example.edu/sfx_local"}

        with patch.object(fetch_papers, "fetch_pubmed_ids", side_effect=RuntimeError("offline")):
            paper = fetch_papers.manual_item_to_paper(item, config, {})

        self.assertTrue(paper["id"].startswith("manual-"))
        self.assertEqual(paper["doi"], "10.1000/example-hf")
        self.assertIn("sfx.example.edu", paper["sfxUrl"])

    def test_add_article_infers_and_dedupes_manual_item(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            config = Path(tmpdir) / "sources.json"
            queue = Path(tmpdir) / "manual_items.json"
            config.write_text(json.dumps({"manual_items": str(queue)}), encoding="utf-8")

            add_article.add_item("doi:10.1000/example-hf", config)
            add_article.add_item("10.1000/example-hf", config)
            items = json.loads(queue.read_text(encoding="utf-8"))

        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["type"], "doi")
        self.assertEqual(items[0]["value"], "10.1000/example-hf")


if __name__ == "__main__":
    unittest.main()
