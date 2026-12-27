"""Unit tests for all OmniExtract built-in extractor plugins (offline)."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

import extractors  # noqa: F401
from core.base import registry
from core.config import Config
from extractors.dev_apps import detect_tech_from_response
from extractors.documents import extract_document_file
from extractors.jobs import normalize_ashby_jobs, normalize_greenhouse_jobs, normalize_lever_jobs
from extractors.maps_places import build_overpass_query, parse_overpass_elements
from extractors.research import parse_arxiv_atom
from extractors.web_zero_key import extract_html_artifacts, parse_feed_or_sitemap_xml


class TestPluginRegistryAndParsers(unittest.TestCase):
    def test_all_builtin_plugins_registered(self) -> None:
        ids = set(registry.ids())
        expected = {
            "web_zero_key",
            "web_feeds",
            "web_ai",
            "maps_places",
            "documents",
            "github_api",
            "itunes_apps",
            "package_registry",
            "site_tech_inspector",
            "arxiv_papers",
            "openalex_works",
            "hacker_news",
            "wikidata",
            "job_boards",
        }
        self.assertTrue(expected.issubset(ids), f"Missing: {expected - ids}")

    def test_extract_html_artifacts(self) -> None:
        html = """
        <html>
          <head>
            <title>Demo Store</title>
            <meta property="og:title" content="Demo OG" />
            <script type="application/ld+json">
              {"@context": "https://schema.org", "@type": "Product", "name": "Widget", "price": "19.99"}
            </script>
          </head>
          <body>
            <table>
              <tr><th>Plan</th><th>Price</th></tr>
              <tr><td>Pro</td><td>$29</td></tr>
            </table>
            <a href="mailto:hello@demostore.test">Email</a>
            <a href="https://github.com/demostore">GH</a>
            <a href="/about">About</a>
            <p>Call us at +1 555-234-5678</p>
          </body>
        </html>
        """
        out = extract_html_artifacts(html, "https://demostore.test")
        self.assertEqual(out["json_ld"][0]["name"], "Widget")
        self.assertEqual(out["tables"][0]["Plan"], "Pro")
        self.assertTrue(any(c["value"] == "hello@demostore.test" for c in out["contacts"]))
        self.assertTrue(any(c["type"] == "social" for c in out["contacts"]))
        self.assertTrue(any(lk["url"] == "https://demostore.test/about" for lk in out["links"]))

    def test_parse_sitemap_and_rss(self) -> None:
        sitemap = """<?xml version="1.0" encoding="UTF-8"?>
        <urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
          <url><loc>https://example.com/</loc><lastmod>2026-01-01</lastmod></url>
        </urlset>"""
        sm_out = parse_feed_or_sitemap_xml(sitemap)
        self.assertEqual(sm_out["sitemap_urls"][0]["loc"], "https://example.com/")

        rss = """<?xml version="1.0"?>
        <rss version="2.0"><channel><title>Feed</title>
          <item><title>Post 1</title><link>https://example.com/1</link><description>&lt;b&gt;Hi&lt;/b&gt;</description></item>
        </channel></rss>"""
        rss_out = parse_feed_or_sitemap_xml(rss)
        self.assertEqual(rss_out["feed_items"][0]["title"], "Post 1")
        self.assertEqual(rss_out["feed_items"][0]["description"], "Hi")

    def test_overpass_query_and_parser(self) -> None:
        q = build_overpass_query((12.9, 77.5, 13.1, 77.7), [("amenity", "cafe")], limit=10)
        self.assertIn('node["amenity"="cafe"]', q)
        elements = [
            {
                "type": "node",
                "id": 123,
                "lat": 12.97,
                "lon": 77.59,
                "tags": {"name": "Bean Lab", "addr:city": "Bengaluru", "website": "https://bean.test"},
            }
        ]
        rows = parse_overpass_elements(elements, "cafe")
        self.assertEqual(rows[0]["name"], "Bean Lab")
        self.assertEqual(rows[0]["osm_url"], "https://www.openstreetmap.org/node/123")

    def test_documents_csv_and_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = Path(tmp) / "sample.csv"
            csv_path.write_text("name,score\nAlice,95\nBob,88\n", encoding="utf-8")
            datasets, warnings = extract_document_file(csv_path)
            self.assertEqual(len(datasets["rows"]), 2)
            self.assertEqual(warnings, [])

            json_path = Path(tmp) / "sample.json"
            json_path.write_text(json.dumps([{"id": 1}, {"id": 2}]), encoding="utf-8")
            jdata, _ = extract_document_file(json_path)
            self.assertEqual(len(jdata["records"]), 2)

    def test_arxiv_atom_parser(self) -> None:
        xml = """<?xml version="1.0" encoding="UTF-8"?>
        <feed xmlns="http://www.w3.org/2005/Atom" xmlns:arxiv="http://arxiv.org/schemas/atom">
          <entry>
            <id>http://arxiv.org/abs/2601.00001v1</id>
            <title>Test   Paper</title>
            <summary>Abstract text here.</summary>
            <published>2026-01-01T00:00:00Z</published>
            <author><name>Jane Doe</name></author>
            <category term="cs.AI" />
            <link title="pdf" href="http://arxiv.org/pdf/2601.00001v1" />
          </entry>
        </feed>"""
        rows = parse_arxiv_atom(xml)
        self.assertEqual(rows[0]["title"], "Test Paper")
        self.assertEqual(rows[0]["authors"], "Jane Doe")
        self.assertEqual(rows[0]["pdf_url"], "http://arxiv.org/pdf/2601.00001v1")

    def test_job_board_normalizers(self) -> None:
        gh = normalize_greenhouse_jobs(
            {"jobs": [{"title": "SWE", "departments": [{"name": "Eng"}], "location": {"name": "Remote"}, "absolute_url": "https://gh/1", "content": "<p>Python</p>"}]},
            "acme",
        )
        self.assertEqual(gh[0]["title"], "SWE")
        self.assertEqual(gh[0]["description_snippet"], "Python")

        lv = normalize_lever_jobs(
            [{"text": "PM", "categories": {"team": "Product", "location": "NYC"}, "hostedUrl": "https://lv/1", "descriptionPlain": "Lead"}],
            "acme",
        )
        self.assertEqual(lv[0]["department"], "Product")

        ab = normalize_ashby_jobs(
            {"jobs": [{"title": "MLE", "department": "AI", "location": "SF", "jobUrl": "https://ab/1", "isRemote": True}]},
            "acme",
        )
        self.assertEqual(ab[0]["title"], "MLE")
        self.assertTrue(ab[0]["is_remote"])

    def test_detect_tech_from_response(self) -> None:
        tech = detect_tech_from_response(
            '<html><head><meta name="generator" content="Hugo 0.125" /></head><body><div id="__next"></div></body></html>',
            {"Server": "cloudflare"},
        )
        names = {t["technology"] for t in tech}
        self.assertIn("Next.js", names)
        self.assertIn("Cloudflare", names)
        self.assertIn("Hugo 0.125", names)

    @patch("extractors.research.httpx.Client")
    def test_hacker_news_plugin_mocked(self, mock_client_cls: MagicMock) -> None:
        mock_resp = MagicMock()
        mock_resp.json.return_value = {
            "hits": [{"title": "OmniExtract Launch", "author": "alice", "points": 150, "num_comments": 20, "objectID": "42", "url": "https://example.com"}]
        }
        mock_resp.raise_for_status.return_value = None
        mock_client = mock_client_cls.return_value.__enter__.return_value
        mock_client.get.return_value = mock_resp

        bundle = registry.get("hacker_news").run({"query": "omniextract", "limit": 5}, Config())
        self.assertTrue(bundle.ok)
        self.assertEqual(bundle.datasets["stories"][0]["points"], 150)


if __name__ == "__main__":
    unittest.main()
