"""Research, Knowledge & News extractors powered by 100% free official APIs."""

from __future__ import annotations

import time
import xml.etree.ElementTree as ET
from typing import Any, Dict, List

import httpx

from core.base import BaseExtractor, ProgressCallback
from core.config import Config
from core.models import ExtractionBundle, ExtractorCategory, ExtractorMeta, FieldSpec


def _safe_xml_parse(text: str) -> ET.Element:
    try:
        import defusedxml.ElementTree as SafeET

        return SafeET.fromstring(text)
    except ImportError:
        return ET.fromstring(text)


def parse_arxiv_atom(xml_text: str) -> List[Dict[str, Any]]:
    """Parses arXiv Atom XML feed into structured paper records."""
    ns = {"a": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}
    root = _safe_xml_parse(xml_text)
    rows: List[Dict[str, Any]] = []
    for entry in root.findall("a:entry", ns):
        title = " ".join((entry.findtext("a:title", "", ns) or "").split())
        summary = " ".join((entry.findtext("a:summary", "", ns) or "").split())
        authors = [a.findtext("a:name", "", ns) for a in entry.findall("a:author", ns)]
        categories = [c.attrib.get("term", "") for c in entry.findall("a:category", ns)]
        pdf_url = ""
        abs_url = entry.findtext("a:id", "", ns)
        for link in entry.findall("a:link", ns):
            if link.attrib.get("title") == "pdf":
                pdf_url = link.attrib.get("href", "")
        rows.append(
            {
                "title": title,
                "authors": ", ".join(a for a in authors if a),
                "published": entry.findtext("a:published", "", ns),
                "updated": entry.findtext("a:updated", "", ns),
                "categories": ", ".join(c for c in categories if c),
                "doi": entry.findtext("arxiv:doi", "", ns),
                "summary": summary[:600],
                "pdf_url": pdf_url,
                "arxiv_url": abs_url,
            }
        )
    return rows


class ArxivExtractor(BaseExtractor):
    """Searches scientific preprints via the free official arXiv API."""

    meta = ExtractorMeta(
        id="arxiv_papers",
        name="arXiv Research Papers",
        category=ExtractorCategory.RESEARCH,
        description="Searches arXiv preprints with authors, dates, categories, abstracts, DOIs, and PDF links.",
        icon="📚",
        requires_api_key=False,
        api_key_note="100% Free — official public API",
        tags=["arxiv", "papers", "research", "science", "free"],
        fields=[
            FieldSpec(
                name="query",
                label="Search Query",
                field_type="text",
                placeholder="e.g., structured web extraction OR LLM agents",
                required=True,
            ),
            FieldSpec(
                name="limit",
                label="Max Papers",
                field_type="number",
                default=25,
                min_value=1,
                max_value=100,
            ),
        ],
    )

    def run(
        self,
        params: Dict[str, Any],
        config: Config,
        progress_callback: ProgressCallback = None,
    ) -> ExtractionBundle:
        start = time.time()
        query = str(params.get("query", "")).strip()
        limit = max(1, min(100, int(params.get("limit", 25))))
        if not query:
            return ExtractionBundle(
                extractor_id=self.meta.id, source="", errors=["Please enter a search query."]
            )
        if progress_callback:
            progress_callback(f"Querying arXiv for '{query}'...", 0.5)
        try:
            with httpx.Client(headers={"User-Agent": config.user_agent()}, follow_redirects=True, timeout=25.0) as client:
                resp = client.get(
                    "https://export.arxiv.org/api/query",
                    params={
                        "search_query": f"all:{query}",
                        "start": 0,
                        "max_results": limit,
                        "sortBy": "submittedDate",
                        "sortOrder": "descending",
                    },
                )
                resp.raise_for_status()
            rows = parse_arxiv_atom(resp.text)
        except Exception as exc:
            return ExtractionBundle(
                extractor_id=self.meta.id,
                source=query,
                errors=[f"arXiv API error: {exc}"],
                elapsed_seconds=time.time() - start,
            )
        if progress_callback:
            progress_callback("Done!", 1.0)
        return ExtractionBundle(
            extractor_id=self.meta.id,
            source=query,
            datasets={"papers": rows},
            elapsed_seconds=time.time() - start,
        )


class OpenAlexExtractor(BaseExtractor):
    """Searches scholarly papers, citations, and open-access PDFs via OpenAlex API."""

    meta = ExtractorMeta(
        id="openalex_works",
        name="OpenAlex Scholarly Works",
        category=ExtractorCategory.RESEARCH,
        description="Extracts peer-reviewed papers, citation counts, venues, authors, DOIs, and open-access links via the free OpenAlex API.",
        icon="🎓",
        requires_api_key=False,
        api_key_note="100% Free — official public API (add CONTACT_EMAIL in .env for polite pool)",
        tags=["openalex", "citations", "papers", "academic", "free"],
        fields=[
            FieldSpec(
                name="query",
                label="Search Query",
                field_type="text",
                placeholder="e.g., retrieval augmented generation",
                required=True,
            ),
            FieldSpec(
                name="limit",
                label="Max Works",
                field_type="number",
                default=25,
                min_value=1,
                max_value=100,
            ),
        ],
    )

    def run(
        self,
        params: Dict[str, Any],
        config: Config,
        progress_callback: ProgressCallback = None,
    ) -> ExtractionBundle:
        start = time.time()
        query = str(params.get("query", "")).strip()
        limit = max(1, min(100, int(params.get("limit", 25))))
        if not query:
            return ExtractionBundle(
                extractor_id=self.meta.id, source="", errors=["Please enter a search query."]
            )
        if progress_callback:
            progress_callback(f"Querying OpenAlex for '{query}'...", 0.5)
        req_params: Dict[str, Any] = {
            "search": query,
            "per-page": limit,
            "sort": "cited_by_count:desc",
        }
        if config.contact_email:
            req_params["mailto"] = config.contact_email
        try:
            with httpx.Client(headers={"User-Agent": config.user_agent()}, follow_redirects=True, timeout=25.0) as client:
                resp = client.get("https://api.openalex.org/works", params=req_params)
                resp.raise_for_status()
                results = resp.json().get("results", [])
        except Exception as exc:
            return ExtractionBundle(
                extractor_id=self.meta.id,
                source=query,
                errors=[f"OpenAlex API error: {exc}"],
                elapsed_seconds=time.time() - start,
            )

        rows = []
        for w in results:
            authors = [
                (a.get("author") or {}).get("display_name", "")
                for a in (w.get("authorships") or [])[:10]
            ]
            venue = ((w.get("primary_location") or {}).get("source") or {}).get("display_name", "")
            oa = w.get("open_access") or {}
            rows.append(
                {
                    "title": w.get("title", ""),
                    "year": w.get("publication_year", ""),
                    "cited_by_count": w.get("cited_by_count", 0),
                    "authors": ", ".join(a for a in authors if a),
                    "venue": venue or "",
                    "doi": w.get("doi") or "",
                    "open_access_url": oa.get("oa_url") or "",
                    "openalex_id": w.get("id", ""),
                }
            )
        if progress_callback:
            progress_callback("Done!", 1.0)
        return ExtractionBundle(
            extractor_id=self.meta.id,
            source=query,
            datasets={"works": rows},
            elapsed_seconds=time.time() - start,
        )


class HackerNewsExtractor(BaseExtractor):
    """Searches Hacker News stories via the free official Algolia HN Search API."""

    meta = ExtractorMeta(
        id="hacker_news",
        name="Hacker News Search",
        category=ExtractorCategory.RESEARCH,
        description="Extracts trending discussions, points, comments, authors, and URLs from Hacker News via the free Algolia API.",
        icon="🔥",
        requires_api_key=False,
        api_key_note="100% Free — official public API",
        tags=["hackernews", "tech-news", "trends", "free"],
        fields=[
            FieldSpec(
                name="query",
                label="Search Topic",
                field_type="text",
                placeholder="e.g., open source scraper",
                required=True,
            ),
            FieldSpec(
                name="limit",
                label="Max Stories",
                field_type="number",
                default=30,
                min_value=1,
                max_value=100,
            ),
        ],
    )

    def run(
        self,
        params: Dict[str, Any],
        config: Config,
        progress_callback: ProgressCallback = None,
    ) -> ExtractionBundle:
        start = time.time()
        query = str(params.get("query", "")).strip()
        limit = max(1, min(100, int(params.get("limit", 30))))
        if not query:
            return ExtractionBundle(
                extractor_id=self.meta.id, source="", errors=["Please enter a search topic."]
            )
        if progress_callback:
            progress_callback(f"Searching Hacker News for '{query}'...", 0.5)
        try:
            with httpx.Client(headers={"User-Agent": config.user_agent()}, follow_redirects=True, timeout=20.0) as client:
                resp = client.get(
                    "https://hn.algolia.com/api/v1/search",
                    params={"query": query, "tags": "story", "hitsPerPage": limit},
                )
                resp.raise_for_status()
                hits = resp.json().get("hits", [])
        except Exception as exc:
            return ExtractionBundle(
                extractor_id=self.meta.id,
                source=query,
                errors=[f"HN API error: {exc}"],
                elapsed_seconds=time.time() - start,
            )
        rows = [
            {
                "title": h.get("title", ""),
                "author": h.get("author", ""),
                "points": h.get("points", 0),
                "num_comments": h.get("num_comments", 0),
                "created_at": h.get("created_at", ""),
                "url": h.get("url") or "",
                "hn_url": f"https://news.ycombinator.com/item?id={h.get('objectID', '')}",
            }
            for h in hits
        ]
        if progress_callback:
            progress_callback("Done!", 1.0)
        return ExtractionBundle(
            extractor_id=self.meta.id,
            source=query,
            datasets={"stories": rows},
            elapsed_seconds=time.time() - start,
        )


class WikidataExtractor(BaseExtractor):
    """Searches structured knowledge-graph entities via the free official Wikidata API."""

    meta = ExtractorMeta(
        id="wikidata",
        name="Wikidata Entity Lookup",
        category=ExtractorCategory.RESEARCH,
        description="Queries Wikidata for entities, Q-IDs, descriptions, aliases, and concept URLs via the free Wikimedia API.",
        icon="🧠",
        requires_api_key=False,
        api_key_note="100% Free — official public API",
        tags=["wikidata", "knowledge-graph", "entities", "free"],
        fields=[
            FieldSpec(
                name="query",
                label="Entity Search Query",
                field_type="text",
                placeholder="e.g., OpenAI or Python programming language",
                required=True,
            ),
            FieldSpec(
                name="language",
                label="Language Code",
                field_type="text",
                default="en",
            ),
            FieldSpec(
                name="limit",
                label="Max Entities",
                field_type="number",
                default=20,
                min_value=1,
                max_value=50,
            ),
        ],
    )

    def run(
        self,
        params: Dict[str, Any],
        config: Config,
        progress_callback: ProgressCallback = None,
    ) -> ExtractionBundle:
        start = time.time()
        query = str(params.get("query", "")).strip()
        lang = str(params.get("language", "en")).strip() or "en"
        limit = max(1, min(50, int(params.get("limit", 20))))
        if not query:
            return ExtractionBundle(
                extractor_id=self.meta.id, source="", errors=["Please enter a query."]
            )
        if progress_callback:
            progress_callback(f"Querying Wikidata for '{query}'...", 0.5)
        try:
            with httpx.Client(headers={"User-Agent": config.user_agent()}, follow_redirects=True, timeout=20.0) as client:
                resp = client.get(
                    "https://www.wikidata.org/w/api.php",
                    params={
                        "action": "wbsearchentities",
                        "search": query,
                        "language": lang,
                        "format": "json",
                        "limit": limit,
                    },
                )
                resp.raise_for_status()
                results = resp.json().get("search", [])
        except Exception as exc:
            return ExtractionBundle(
                extractor_id=self.meta.id,
                source=query,
                errors=[f"Wikidata API error: {exc}"],
                elapsed_seconds=time.time() - start,
            )
        rows = [
            {
                "id": item.get("id", ""),
                "label": item.get("label", ""),
                "description": item.get("description", ""),
                "aliases": ", ".join(item.get("aliases") or []),
                "concept_url": item.get("concepturi", ""),
                "wikidata_url": f"https://www.wikidata.org/wiki/{item.get('id', '')}",
            }
            for item in results
        ]
        if progress_callback:
            progress_callback("Done!", 1.0)
        return ExtractionBundle(
            extractor_id=self.meta.id,
            source=query,
            datasets={"entities": rows},
            elapsed_seconds=time.time() - start,
        )
