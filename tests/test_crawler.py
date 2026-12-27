"""Unit tests for core.crawler."""

from __future__ import annotations

import types
import unittest

from core.crawler import detect_challenge_page, extract_markdown_text, normalize_url


class TestCrawlerHelpers(unittest.TestCase):
    def test_normalize_url_strips_fragments_and_tracking(self) -> None:
        url = "HTTPS://Example.COM:443/shop/items/?utm_source=x&b=2&a=1#top"
        self.assertEqual(normalize_url(url), "https://example.com/shop/items?a=1&b=2")

    def test_extract_markdown_text_across_crawl4ai_versions(self) -> None:
        # String markdown
        self.assertEqual(extract_markdown_text(types.SimpleNamespace(markdown="hello")), "hello")
        # Crawl4AI 0.5+ MarkdownGenerationResult object
        res_obj = types.SimpleNamespace(
            markdown=types.SimpleNamespace(fit_markdown="fit text", raw_markdown="raw text")
        )
        self.assertEqual(extract_markdown_text(res_obj), "fit text")
        # Legacy markdown_v2 object
        legacy_obj = types.SimpleNamespace(
            markdown=None,
            markdown_v2=types.SimpleNamespace(fit_markdown="v2 fit", raw_markdown="v2 raw"),
        )
        self.assertEqual(extract_markdown_text(legacy_obj), "v2 fit")

    def test_detect_challenge_page(self) -> None:
        self.assertTrue(detect_challenge_page(403, "<html>Checking your browser... cf-challenge</html>"))
        self.assertFalse(detect_challenge_page(200, "<html><body><h1>Welcome to our store</h1></body></html>"))


if __name__ == "__main__":
    unittest.main()
