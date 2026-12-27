"""Unit tests for core.exporter and core.cache."""

from __future__ import annotations

import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from core.cache import LocalCache
from core.exporter import MultiFormatExporter


class TestExporterAndCache(unittest.TestCase):
    def test_export_all_formats_into_timestamped_dir(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            exporter = MultiFormatExporter(tmp)
            data = {
                "providers": [
                    {"name": "Acme Clinic", "price_display": "$50", "attributes": {"rating": 4.9}},
                ],
                "faqs": [
                    {"question": "Hours?", "answer": "9am-5pm"},
                ],
            }
            run_dir, files = exporter.export_all_requested(
                data,
                export_formats=["master_excel", "individual_excels", "csv", "json", "jsonl", "sqlite", "markdown"],
                source="https://example.com",
                run_prefix="test_run",
            )
            self.assertTrue(run_dir.exists())
            names = {f.name for f in files}
            self.assertIn("Master_Extraction_Database.xlsx", names)
            self.assertIn("extracted_data.json", names)
            self.assertIn("extracted_data.jsonl", names)
            self.assertIn("extracted_data.db", names)
            self.assertIn("knowledge_base.md", names)
            self.assertIn("providers.csv", names)

            # Verify JSONL
            jsonl_lines = (run_dir / "extracted_data.jsonl").read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(jsonl_lines), 2)
            self.assertEqual(json.loads(jsonl_lines[0])["_dataset"], "providers")

            # Verify SQLite
            with closing(sqlite3.connect(run_dir / "extracted_data.db")) as conn:
                count = conn.execute("SELECT COUNT(*) FROM providers").fetchone()[0]
                self.assertEqual(count, 1)

    def test_local_cache_and_history(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cache = LocalCache(Path(tmp))
            cache.set_page("https://example.com", {"url": "https://example.com", "title": "Ex"})
            hit = cache.get_page("https://example.com")
            self.assertIsNotNone(hit)
            self.assertEqual(hit["title"], "Ex")

            cache.record_run("web_zero_key", "https://example.com", 5, 1.2, "ok", tmp, [], "2026-01-01T00:00:00+00:00")
            runs = cache.list_runs()
            self.assertEqual(len(runs), 1)
            self.assertEqual(runs[0]["total_records"], 5)


if __name__ == "__main__":
    unittest.main()
