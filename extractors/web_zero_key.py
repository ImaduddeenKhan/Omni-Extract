"""Zero-key deterministic web extractors: HTML tables, JSON-LD, contacts, meta, sitemaps, and RSS."""

from __future__ import annotations

import json
import re
import time
import xml.etree.ElementTree as ET
from typing import Any, Dict, List
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup

from core.base import BaseExtractor, ProgressCallback
from core.config import Config
from core.crawler import WebCrawler
from core.extractor import run_async_safely
from core.models import ExtractionBundle, ExtractorCategory, ExtractorMeta, FieldSpec

EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}")
PHONE_RE = re.compile(r"(?:\+?\d{1,3}[\s\-\.]?)?(?:\(?\d{2,4}\)?[\s\-\.]?)\d{3,4}[\s\-\.]?\d{3,4}")
SOCIAL_DOMAINS = (
    "linkedin.com",
    "twitter.com",
    "x.com",
    "facebook.com",
    "instagram.com",
    "youtube.com",
    "github.com",
    "tiktok.com",
    "discord.gg",
    "t.me",
)


def _safe_xml_parse(xml_text: str) -> ET.Element:
    """Uses defusedxml when installed to avoid entity-expansion attacks."""
    try:
        import defusedxml.ElementTree as SafeET

        return SafeET.fromstring(xml_text)
    except ImportError:
        return ET.fromstring(xml_text)


def _strip_ns(tag: str) -> str:
    return tag.split("}", 1)[1] if "}" in tag else tag


def extract_html_artifacts(html: str, base_url: str) -> Dict[str, List[Dict[str, Any]]]:
    """Deterministically extracts metadata, JSON-LD, tables, contacts, and links from HTML."""
    soup = BeautifulSoup(html or "", "html.parser")

    # 1. Metadata & OpenGraph
    meta_rows: List[Dict[str, Any]] = []
    title = soup.title.string.strip() if soup.title and soup.title.string else ""
    if title:
        meta_rows.append({"kind": "title", "key": "title", "value": title})
    canonical = soup.find("link", rel="canonical")
    if canonical and canonical.get("href"):
        meta_rows.append({"kind": "link", "key": "canonical", "value": canonical["href"]})
    for tag in soup.find_all("meta"):
        key = tag.get("property") or tag.get("name") or tag.get("http-equiv")
        val = tag.get("content")
        if key and val:
            kind = "opengraph" if str(key).startswith("og:") else "twitter" if str(key).startswith("twitter:") else "meta"
            meta_rows.append({"kind": kind, "key": str(key).strip(), "value": str(val).strip()})

    # 2. JSON-LD / Schema.org
    json_ld_rows: List[Dict[str, Any]] = []

    def _collect_ld(node: Any, source_idx: int) -> None:
        if isinstance(node, list):
            for elem in node:
                _collect_ld(elem, source_idx)
        elif isinstance(node, dict):
            if "@graph" in node and isinstance(node["@graph"], list):
                _collect_ld(node["@graph"], source_idx)
                return
            flat: Dict[str, Any] = {
                "block_index": source_idx,
                "schema_type": str(node.get("@type", "")),
                "name": str(node.get("name", "")),
                "description": str(node.get("description", ""))[:500],
                "url": str(node.get("url", "")),
            }
            for k, v in node.items():
                if k in ("@context", "@type", "name", "description", "url"):
                    continue
                flat[k] = json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v
            json_ld_rows.append(flat)

    for idx, script in enumerate(soup.find_all("script", type=re.compile(r"ld\+json", re.I)), 1):
        raw = (script.string or script.get_text() or "").strip()
        if not raw:
            continue
        try:
            _collect_ld(json.loads(raw), idx)
        except Exception:
            continue

    # 3. HTML Tables
    table_rows: List[Dict[str, Any]] = []
    for t_idx, table in enumerate(soup.find_all("table"), 1):
        trs = table.find_all("tr")
        if not trs:
            continue
        headers: List[str] = []
        data_start = 0
        first_ths = trs[0].find_all("th")
        if first_ths:
            headers = [th.get_text(" ", strip=True) or f"col_{i+1}" for i, th in enumerate(first_ths)]
            data_start = 1
        else:
            first_tds = trs[0].find_all("td")
            headers = [f"col_{i+1}" for i in range(len(first_tds))]
        for r_idx, tr in enumerate(trs[data_start:], 1):
            cells = [td.get_text(" ", strip=True) for td in tr.find_all(["td", "th"])]
            if not any(cells):
                continue
            row_dict: Dict[str, Any] = {"table_index": t_idx, "row_index": r_idx}
            for c_idx, val in enumerate(cells):
                col_name = headers[c_idx] if c_idx < len(headers) else f"col_{c_idx+1}"
                row_dict[col_name] = val
            table_rows.append(row_dict)

    # 4. Contacts (emails, phones, social profiles)
    contacts_rows: List[Dict[str, Any]] = []
    seen_contacts: set[tuple[str, str]] = set()

    def _add_contact(ctype: str, val: str, source: str) -> None:
        key = (ctype, val.lower())
        if key not in seen_contacts and val:
            seen_contacts.add(key)
            contacts_rows.append({"type": ctype, "value": val, "source": source})

    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        lower = href.lower()
        if lower.startswith("mailto:"):
            addr = href[7:].split("?")[0].strip()
            _add_contact("email", addr, "mailto")
        elif lower.startswith("tel:"):
            num = href[4:].strip()
            _add_contact("phone", num, "tel")
        else:
            full = urljoin(base_url, href)
            netloc = urlparse(full).netloc.lower()
            if any(sd in netloc for sd in SOCIAL_DOMAINS):
                _add_contact("social", full, netloc)

    text_soup = BeautifulSoup(str(soup), "html.parser")
    for noise in text_soup(["script", "style", "noscript", "svg"]):
        noise.decompose()
    plain_text = text_soup.get_text(" ", strip=True)

    for em in EMAIL_RE.findall(plain_text):
        if not em.lower().endswith((".png", ".jpg", ".svg", ".webp", ".gif")):
            _add_contact("email", em, "page_text")

    for ph in PHONE_RE.findall(plain_text):
        digits = re.sub(r"\D", "", ph)
        if 8 <= len(digits) <= 15:
            _add_contact("phone", ph.strip(), "page_text")

    # 5. Links
    base_domain = urlparse(base_url).netloc.lower()
    links_rows: List[Dict[str, Any]] = []
    seen_links: set[str] = set()
    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        if not href or href.startswith(("#", "javascript:", "mailto:", "tel:", "data:")):
            continue
        full = urljoin(base_url, href)
        parsed = urlparse(full)
        if parsed.scheme not in ("http", "https") or full in seen_links:
            continue
        seen_links.add(full)
        links_rows.append(
            {
                "anchor_text": a.get_text(" ", strip=True)[:150],
                "url": full,
                "link_type": "internal" if parsed.netloc.lower() == base_domain else "external",
            }
        )

    return {
        "metadata": meta_rows,
        "json_ld": json_ld_rows,
        "tables": table_rows,
        "contacts": contacts_rows,
        "links": links_rows,
    }


def parse_feed_or_sitemap_xml(xml_text: str, source_url: str = "") -> Dict[str, List[Dict[str, Any]]]:
    """Parses RSS, Atom, or XML sitemap / sitemapindex documents."""
    root = _safe_xml_parse(xml_text)
    root_tag = _strip_ns(root.tag).lower()

    if root_tag == "urlset":
        urls = []
        for url_el in root:
            if _strip_ns(url_el.tag).lower() != "url":
                continue
            item: Dict[str, Any] = {"source": source_url}
            for child in url_el:
                item[_strip_ns(child.tag).lower()] = (child.text or "").strip()
            if item.get("loc"):
                urls.append(item)
        return {"sitemap_urls": urls}

    if root_tag == "sitemapindex":
        sitemaps = []
        for sm_el in root:
            if _strip_ns(sm_el.tag).lower() != "sitemap":
                continue
            item = {"source": source_url}
            for child in sm_el:
                item[_strip_ns(child.tag).lower()] = (child.text or "").strip()
            if item.get("loc"):
                sitemaps.append(item)
        return {"child_sitemaps": sitemaps}

    if root_tag == "rss":
        entries = []
        for channel in root:
            for child in channel:
                if _strip_ns(child.tag).lower() != "item":
                    continue
                row: Dict[str, Any] = {"feed_url": source_url}
                for field in child:
                    name = _strip_ns(field.tag).lower()
                    val = (field.text or "").strip()
                    if name == "description" and val:
                        val = BeautifulSoup(val, "html.parser").get_text(" ", strip=True)[:400]
                    if name == "category" and row.get("category"):
                        row["category"] = f"{row['category']}, {val}"
                    else:
                        row[name] = val
                entries.append(row)
        return {"feed_items": entries}

    if root_tag == "feed":
        entries = []
        for child in root:
            if _strip_ns(child.tag).lower() != "entry":
                continue
            row = {"feed_url": source_url}
            for field in child:
                name = _strip_ns(field.tag).lower()
                if name == "link":
                    row["link"] = field.attrib.get("href", "") or (field.text or "").strip()
                elif name == "author":
                    author_name = next(
                        ((c.text or "").strip() for c in field if _strip_ns(c.tag).lower() == "name"),
                        "",
                    )
                    row["author"] = author_name
                elif name in ("summary", "content"):
                    txt = (field.text or "").strip()
                    row[name] = BeautifulSoup(txt, "html.parser").get_text(" ", strip=True)[:400]
                else:
                    row[name] = (field.text or "").strip()
            entries.append(row)
        return {"feed_items": entries}

    raise ValueError(f"Unsupported XML root element: <{root_tag}>. Expected RSS, Atom, or Sitemap XML.")


class ZeroKeyWebExtractor(BaseExtractor):
    """Extracts tables, JSON-LD, OpenGraph metadata, contacts, and links with zero API keys."""

    meta = ExtractorMeta(
        id="web_zero_key",
        name="Zero-Key Web Structured Extractor",
        category=ExtractorCategory.WEB,
        description="Extracts HTML tables, JSON-LD / Schema.org, OpenGraph metadata, emails, phones, social links, and all hyperlinks — no LLM key needed.",
        icon="🕸️",
        requires_api_key=False,
        api_key_note="100% Free — runs locally with zero API keys",
        tags=["html", "tables", "json-ld", "contacts", "metadata", "free"],
        fields=[
            FieldSpec(
                name="url",
                label="Website URL",
                field_type="text",
                placeholder="https://example.com",
                required=True,
            ),
            FieldSpec(
                name="max_pages",
                label="Max Pages to Crawl",
                field_type="number",
                default=1,
                min_value=1,
                max_value=20,
            ),
            FieldSpec(
                name="use_cache",
                label="Use local page cache",
                field_type="checkbox",
                default=True,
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
        url = str(params.get("url", "")).strip()
        if not url:
            return ExtractionBundle(
                extractor_id=self.meta.id,
                source="",
                errors=["Please provide a website URL."],
            )
        if not url.startswith(("http://", "https://")):
            url = "https://" + url

        max_pages = max(1, int(params.get("max_pages", 1)))
        use_cache = bool(params.get("use_cache", True))

        if progress_callback:
            progress_callback(f"Crawling {url}...", 0.2)

        crawler = WebCrawler(config)
        pages = run_async_safely(crawler.crawl_domain(url, max_pages=max_pages, use_cache=use_cache))

        datasets: Dict[str, List[Dict[str, Any]]] = {
            "metadata": [],
            "json_ld": [],
            "tables": [],
            "contacts": [],
            "links": [],
            "page_index": [],
        }
        warnings: List[str] = []
        errors: List[str] = []

        if progress_callback:
            progress_callback(f"Parsing {len(pages)} page(s)...", 0.7)

        for p in pages:
            if p.error:
                warnings.append(f"{p.url}: {p.error}")
            datasets["page_index"].append(
                {
                    "url": p.url,
                    "title": p.title,
                    "status_code": p.status_code,
                    "word_count": p.word_count,
                    "from_cache": p.from_cache,
                    "error": p.error or "",
                }
            )
            if p.raw_html and not p.challenge_detected:
                parsed = extract_html_artifacts(p.raw_html, p.url)
                for key, rows in parsed.items():
                    for r in rows:
                        datasets[key].append({"source_url": p.url, **r})

        # Drop empty secondary tabs so Excel stays clean
        cleaned = {k: v for k, v in datasets.items() if v}

        if all(p.error for p in pages) and not any(v for k, v in cleaned.items() if k != "page_index"):
            errors.extend(warnings)

        if progress_callback:
            progress_callback("Done!", 1.0)

        return ExtractionBundle(
            extractor_id=self.meta.id,
            source=url,
            datasets=cleaned,
            warnings=warnings,
            errors=errors,
            elapsed_seconds=time.time() - start,
        )


class FeedSitemapExtractor(BaseExtractor):
    """Parses RSS feeds, Atom feeds, and XML sitemaps without any API key."""

    meta = ExtractorMeta(
        id="web_feeds",
        name="Sitemap & RSS/Atom Feed Harvester",
        category=ExtractorCategory.WEB,
        description="Extracts URLs from sitemap.xml / sitemap index files or articles from any RSS/Atom feed.",
        icon="📰",
        requires_api_key=False,
        api_key_note="100% Free — zero API keys required",
        tags=["rss", "atom", "sitemap", "xml", "seo", "free"],
        fields=[
            FieldSpec(
                name="url",
                label="Feed or Sitemap URL",
                field_type="text",
                placeholder="https://example.com/sitemap.xml or https://hnrss.org/frontpage",
                required=True,
            ),
            FieldSpec(
                name="limit",
                label="Max Items",
                field_type="number",
                default=200,
                min_value=1,
                max_value=5000,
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
        url = str(params.get("url", "")).strip()
        if not url:
            return ExtractionBundle(
                extractor_id=self.meta.id,
                source="",
                errors=["Please provide a feed or sitemap URL."],
            )
        if not url.startswith(("http://", "https://")):
            url = "https://" + url
        limit = max(1, int(params.get("limit", 200)))

        if progress_callback:
            progress_callback(f"Fetching XML from {url}...", 0.3)

        try:
            with httpx.Client(
                headers={"User-Agent": config.user_agent()},
                follow_redirects=True,
                timeout=config.crawler_timeout_ms / 1000.0,
            ) as client:
                resp = client.get(url)
                resp.raise_for_status()
            datasets = parse_feed_or_sitemap_xml(resp.text, source_url=str(resp.url))
            datasets = {k: v[:limit] for k, v in datasets.items()}
        except Exception as exc:
            return ExtractionBundle(
                extractor_id=self.meta.id,
                source=url,
                errors=[f"Failed to parse feed/sitemap: {exc}"],
                elapsed_seconds=time.time() - start,
            )

        if progress_callback:
            progress_callback("Done!", 1.0)

        return ExtractionBundle(
            extractor_id=self.meta.id,
            source=url,
            datasets=datasets,
            elapsed_seconds=time.time() - start,
        )
