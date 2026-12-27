"""Lightweight local SQLite cache for crawled pages and extraction run history."""

from __future__ import annotations

import hashlib
import json
import sqlite3
import time
from contextlib import closing
from pathlib import Path
from typing import Any, Dict, List, Optional


class LocalCache:
    """Stores fetched web pages (with TTL) and extraction run history locally."""

    def __init__(self, cache_dir: Path | str):
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.db_path = self.cache_dir / "omniextract_cache.db"
        self._init_db()

    def _connect(self):
        return closing(sqlite3.connect(self.db_path))

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS page_cache (
                    cache_key TEXT PRIMARY KEY,
                    url TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    created_at REAL NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS run_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    extractor_id TEXT NOT NULL,
                    source TEXT NOT NULL,
                    total_records INTEGER NOT NULL,
                    elapsed_seconds REAL NOT NULL,
                    status TEXT NOT NULL,
                    output_dir TEXT NOT NULL,
                    exported_files_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.commit()

    @staticmethod
    def _make_key(url: str) -> str:
        return hashlib.sha256(url.strip().encode("utf-8")).hexdigest()

    def get_page(self, url: str, max_age_seconds: int = 3600) -> Optional[Dict[str, Any]]:
        key = self._make_key(url)
        with self._connect() as conn:
            row = conn.execute(
                "SELECT payload_json, created_at FROM page_cache WHERE cache_key = ?",
                (key,),
            ).fetchone()
        if not row:
            return None
        payload_json, created_at = row
        if (time.time() - created_at) > max_age_seconds:
            return None
        return json.loads(payload_json)

    def set_page(self, url: str, payload: Dict[str, Any]) -> None:
        key = self._make_key(url)
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO page_cache (cache_key, url, payload_json, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (key, url, json.dumps(payload, ensure_ascii=False), time.time()),
            )
            conn.commit()

    def record_run(
        self,
        extractor_id: str,
        source: str,
        total_records: int,
        elapsed_seconds: float,
        status: str,
        output_dir: str,
        exported_files: List[str],
        created_at: str,
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO run_history (
                    extractor_id, source, total_records, elapsed_seconds,
                    status, output_dir, exported_files_json, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    extractor_id,
                    source,
                    total_records,
                    elapsed_seconds,
                    status,
                    output_dir,
                    json.dumps(exported_files, ensure_ascii=False),
                    created_at,
                ),
            )
            conn.commit()

    def list_runs(self, limit: int = 20) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                "SELECT * FROM run_history ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
        results = []
        for r in rows:
            item = dict(r)
            item["exported_files"] = json.loads(item.pop("exported_files_json", "[]"))
            results.append(item)
        return results
