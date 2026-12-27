"""Web crawling and scraping engine powered by Crawl4AI with resilient HTTP fallback.

Includes polite crawling defaults (robots.txt awareness, per-domain rate limiting,
local page caching) and challenge detection so users can complete login or
verification prompts manually in a visible browser window when appropriate.
No CAPTCHA-solving or anti-bot bypass mechanisms are included.
"""

from __future__ import annotations

import asyncio
import logging
import re
import time
from collections import deque
from dataclasses import asdict, dataclass, field
from typing import Dict, List, Optional, Set
from urllib.parse import parse_qsl, urlencode, urljoin, urlparse, urlunparse
from urllib.robotparser import RobotFileParser

import httpx
from bs4 import BeautifulSoup

from .cache import LocalCache
from .config import Config

logger = logging.getLogger("omniextract.crawler")

TRACKING_QUERY_PARAMS = {
    "utm_source",
    "utm_medium",
    "utm_campaign",
    "utm_term",
    "utm_content",
    "fbclid",
    "gclid",
    "mc_cid",
    "mc_eid",
    "ref",
}

CHALLENGE_PATTERNS = re.compile(
    r"(cf-challenge|challenge-platform|g-recaptcha|hcaptcha|turnstile|verify you are human|"
    r"checking your browser|just a moment\.\.\.)",
    re.IGNORECASE,
)

STATIC_EXTENSIONS = re.compile(
    r"\.(pdf|jpg|jpeg|png|gif|webp|zip|tar|gz|svg|ico|css|js|mp4|mp3|wav|woff2?|ttf|eot)$",
    re.IGNORECASE,
)


def normalize_url(url: str) -> str:
    """Canonicalizes a URL by stripping fragments, tracking query params, and trailing slash."""
    raw = (url or "").strip()
    if not raw:
        return ""
    parsed = urlparse(raw)
    scheme = (parsed.scheme or "https").lower()
    netloc = parsed.netloc.lower()
    # Strip default ports
    if scheme == "http" and netloc.endswith(":80"):
        netloc = netloc[:-3]
    elif scheme == "https" and netloc.endswith(":443"):
        netloc = netloc[:-4]
    path = parsed.path or "/"
    if path != "/":
        path = path.rstrip("/")
    query_items = [
        (k, v)
        for k, v in parse_qsl(parsed.query, keep_blank_values=True)
        if k.lower() not in TRACKING_QUERY_PARAMS
    ]
    query = urlencode(sorted(query_items))
    return urlunparse((scheme, netloc, path, "", query, ""))


def extract_markdown_text(crawl_res: object) -> str:
    """Safely extracts markdown string across Crawl4AI versions (0.3–0.6+)."""
    # Newer Crawl4AI: crawl_res.markdown may be a MarkdownGenerationResult object
    md = getattr(crawl_res, "markdown", None)
    if md is not None:
        if isinstance(md, str):
            return md
        fit_md = getattr(md, "fit_markdown", None)
        if isinstance(fit_md, str) and fit_md.strip():
            return fit_md
        raw_md = getattr(md, "raw_markdown", None)
        if isinstance(raw_md, str) and raw_md.strip():
            return raw_md

    # Legacy Crawl4AI: markdown_v2
    md_v2 = getattr(crawl_res, "markdown_v2", None)
    if md_v2 is not None:
        fit_md = getattr(md_v2, "fit_markdown", None)
        if isinstance(fit_md, str) and fit_md.strip():
            return fit_md
        raw_md = getattr(md_v2, "raw_markdown", None)
        if isinstance(raw_md, str) and raw_md.strip():
            return raw_md

    return ""


def detect_challenge_page(status_code: int, html: str) -> bool:
    """Detects likely interactive verification or bot-check interstitial pages."""
    if status_code in (403, 429, 503) and CHALLENGE_PATTERNS.search(html[:8000]):
        return True
    if len(html) < 25000 and CHALLENGE_PATTERNS.search(html):
        # Only flag if the page looks like a lightweight interstitial (little body text)
        lower = html.lower()
        if any(
            marker in lower
            for marker in ("checking your browser", "verify you are human", "just a moment")
        ):
            return True
    return False


@dataclass
class CrawlResult:
    """Represents a crawled page and its cleaned content."""

    url: str
    title: str = ""
    markdown: str = ""
    raw_html: str = ""
    status_code: int = 200
    word_count: int = 0
    discovered_links: List[str] = field(default_factory=list)
    error: Optional[str] = None
    challenge_detected: bool = False
    from_cache: bool = False

    @property
    def ok(self) -> bool:
        return self.error is None and 200 <= self.status_code < 400 and not self.challenge_detected

    def to_cache_dict(self) -> Dict:
        return asdict(self)

    @classmethod
    def from_cache_dict(cls, data: Dict) -> "CrawlResult":
        data = dict(data)
        data["from_cache"] = True
        return cls(**data)


class WebCrawler:
    """Polite website crawler utilizing Crawl4AI (single reused browser session) with HTTP fallback."""

    def __init__(self, config: Optional[Config] = None, cache: Optional[LocalCache] = None):
        self.config = config or Config.load()
        self.cache = cache if cache is not None else (
            LocalCache(self.config.cache_dir) if self.config.enable_cache else None
        )
        self._robots_cache: Dict[str, Optional[RobotFileParser]] = {}
        self._last_request_time: Dict[str, float] = {}
        self.has_crawl4ai = False
        try:
            import crawl4ai  # noqa: F401

            self.has_crawl4ai = True
        except ImportError:
            self.has_crawl4ai = False

    async def _is_allowed_by_robots(self, url: str) -> bool:
        if not self.config.crawler_respect_robots:
            return True
        parsed = urlparse(url)
        origin = f"{parsed.scheme}://{parsed.netloc}"
        if origin not in self._robots_cache:
            rp = RobotFileParser()
            robots_url = f"{origin}/robots.txt"
            try:
                async with httpx.AsyncClient(
                    headers={"User-Agent": self.config.user_agent()},
                    timeout=5.0,
                    follow_redirects=True,
                ) as client:
                    resp = await client.get(robots_url)
                if resp.status_code == 200:
                    rp.parse(resp.text.splitlines())
                    self._robots_cache[origin] = rp
                else:
                    self._robots_cache[origin] = None
            except Exception:
                self._robots_cache[origin] = None

        parser = self._robots_cache.get(origin)
        if parser is None:
            return True
        return parser.can_fetch("*", url)

    async def _apply_rate_limit(self, url: str) -> None:
        delay = self.config.crawler_rate_limit_seconds
        if delay <= 0:
            return
        domain = urlparse(url).netloc.lower()
        last = self._last_request_time.get(domain, 0.0)
        elapsed = time.monotonic() - last
        if elapsed < delay:
            await asyncio.sleep(delay - elapsed)
        self._last_request_time[domain] = time.monotonic()

    def _check_cache(self, url: str, use_cache: bool) -> Optional[CrawlResult]:
        if not use_cache or not self.cache:
            return None
        cached = self.cache.get_page(normalize_url(url))
        if cached:
            return CrawlResult.from_cache_dict(cached)
        return None

    def _store_cache(self, result: CrawlResult) -> None:
        if self.cache and result.ok:
            self.cache.set_page(normalize_url(result.url), result.to_cache_dict())

    async def crawl_single_page(
        self, url: str, use_cache: bool = True, active_crawler: object | None = None
    ) -> CrawlResult:
        """Crawls a single URL using an optional reused Crawl4AI session, or HTTP fallback."""
        cached = self._check_cache(url, use_cache)
        if cached:
            return cached

        if not await self._is_allowed_by_robots(url):
            return CrawlResult(
                url=url,
                status_code=0,
                error="Disallowed by target site's robots.txt (disable 'Respect robots.txt' only if authorized).",
            )

        await self._apply_rate_limit(url)

        if active_crawler is not None:
            try:
                res = await self._crawl_with_active_crawler(active_crawler, url)
                self._store_cache(res)
                return res
            except Exception as e:
                logger.warning(f"Crawl4AI error for {url}: {e}. Falling back to HTTP.")
                res = await self._crawl_with_http(url)
                self._store_cache(res)
                return res

        if self.has_crawl4ai:
            try:
                res = await self._crawl_with_crawl4ai(url)
                self._store_cache(res)
                return res
            except Exception as e:
                logger.warning(f"Crawl4AI error for {url}: {e}. Falling back to HTTP.")

        res = await self._crawl_with_http(url)
        self._store_cache(res)
        return res

    async def crawl_domain(
        self, start_url: str, max_pages: int = 1, use_cache: bool = True
    ) -> List[CrawlResult]:
        """Crawls a domain starting at ``start_url``, reusing a single browser session."""
        norm_start = normalize_url(start_url)
        domain = urlparse(norm_start).netloc.lower()

        visited: Set[str] = set()
        queued: Set[str] = {norm_start}
        to_visit: deque[str] = deque([start_url])
        results: List[CrawlResult] = []

        async def _run_loop(active_crawler: object | None) -> None:
            while to_visit and len(results) < max_pages:
                current_url = to_visit.popleft()
                norm_current = normalize_url(current_url)
                if norm_current in visited:
                    continue
                visited.add(norm_current)

                logger.info(f"Crawling ({len(results) + 1}/{max_pages}): {current_url}")
                result = await self.crawl_single_page(
                    current_url, use_cache=use_cache, active_crawler=active_crawler
                )
                results.append(result)

                if len(results) < max_pages and result.ok:
                    for link in result.discovered_links:
                        norm_link = normalize_url(link)
                        parsed_link = urlparse(norm_link)
                        if (
                            parsed_link.netloc.lower() == domain
                            and norm_link not in visited
                            and norm_link not in queued
                            and not STATIC_EXTENSIONS.search(parsed_link.path)
                        ):
                            queued.add(norm_link)
                            to_visit.append(link)

        if self.has_crawl4ai:
            try:
                from crawl4ai import AsyncWebCrawler, BrowserConfig

                browser_cfg = BrowserConfig(
                    headless=self.config.crawler_headless,
                    verbose=False,
                    extra_args=["--disable-gpu", "--no-sandbox", "--disable-dev-shm-usage"],
                )
                async with AsyncWebCrawler(config=browser_cfg) as crawler:
                    await _run_loop(crawler)
                return results
            except Exception as e:
                logger.warning(f"Failed to start shared Crawl4AI session ({e}). Falling back to HTTP.")

        await _run_loop(None)
        return results

    async def _crawl_with_active_crawler(self, crawler: object, url: str) -> CrawlResult:
        """Runs a crawl against an already-open AsyncWebCrawler session."""
        from crawl4ai import CacheMode, CrawlerRunConfig

        run_cfg = CrawlerRunConfig(
            cache_mode=CacheMode.BYPASS,
            wait_until="domcontentloaded",
            page_timeout=self.config.crawler_timeout_ms,
            delay_before_return_html=0.8,
            scan_full_page=self.config.crawler_auto_scroll,
            scroll_delay=0.3,
        )

        crawl_res = await crawler.arun(url=url, config=run_cfg)  # type: ignore[attr-defined]
        if not crawl_res.success:
            raise RuntimeError(f"Crawl4AI failed: {crawl_res.error_message}")

        html = crawl_res.html or ""
        status_code = int(crawl_res.status_code or 200)
        soup = BeautifulSoup(html, "html.parser")
        title = self._extract_title(soup, url)
        links = self._extract_links(url, soup)
        markdown_content = extract_markdown_text(crawl_res) or self._html_to_clean_markdown(soup)

        challenge = detect_challenge_page(status_code, html)
        error = None
        if challenge:
            error = (
                "Interactive verification or bot-check page detected. "
                "Disable headless mode and complete verification manually in a browser window, "
                "or use an official API / local export instead."
            )
        elif status_code >= 400:
            error = f"HTTP {status_code} returned for {url}"

        return CrawlResult(
            url=url,
            title=title,
            markdown=markdown_content,
            raw_html=html,
            status_code=status_code,
            word_count=len(markdown_content.split()),
            discovered_links=links,
            error=error,
            challenge_detected=challenge,
        )

    async def _crawl_with_crawl4ai(self, url: str) -> CrawlResult:
        """Opens a Crawl4AI browser for a single URL crawl."""
        from crawl4ai import AsyncWebCrawler, BrowserConfig

        browser_cfg = BrowserConfig(
            headless=self.config.crawler_headless,
            verbose=False,
            extra_args=["--disable-gpu", "--no-sandbox", "--disable-dev-shm-usage"],
        )
        async with AsyncWebCrawler(config=browser_cfg) as crawler:
            return await self._crawl_with_active_crawler(crawler, url)

    async def _crawl_with_http(self, url: str) -> CrawlResult:
        """Fast HTTP fallback using httpx + BeautifulSoup with explicit error reporting."""
        headers = {
            "User-Agent": self.config.user_agent(),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
        }
        try:
            async with httpx.AsyncClient(
                headers=headers,
                follow_redirects=True,
                timeout=self.config.crawler_timeout_ms / 1000.0,
            ) as client:
                resp = await client.get(url)
        except Exception as exc:
            return CrawlResult(
                url=url,
                title=url,
                status_code=0,
                error=f"HTTP request failed: {exc}",
            )

        html = resp.text or ""
        soup = BeautifulSoup(html, "html.parser")
        title = self._extract_title(soup, str(resp.url))
        links = self._extract_links(str(resp.url), soup)
        markdown_content = self._html_to_clean_markdown(soup)
        challenge = detect_challenge_page(resp.status_code, html)

        error = None
        if challenge:
            error = (
                "Interactive verification or bot-check page detected. "
                "Complete it manually in a visible browser or use an official API."
            )
        elif resp.status_code >= 400:
            error = f"HTTP {resp.status_code} {resp.reason_phrase}"

        return CrawlResult(
            url=str(resp.url),
            title=title,
            markdown=markdown_content,
            raw_html=html,
            status_code=resp.status_code,
            word_count=len(markdown_content.split()),
            discovered_links=links,
            error=error,
            challenge_detected=challenge,
        )

    @staticmethod
    def _extract_title(soup: BeautifulSoup, fallback: str) -> str:
        if soup.title and soup.title.string:
            t = soup.title.string.strip()
            if t:
                return t
        if soup.h1:
            t = soup.h1.get_text(strip=True)
            if t:
                return t
        return fallback

    def _extract_links(self, base_url: str, soup: BeautifulSoup) -> List[str]:
        """Extracts valid absolute links preserving order."""
        links: List[str] = []
        for a in soup.find_all("a", href=True):
            href = a["href"].strip()
            if not href or href.startswith(("javascript:", "mailto:", "tel:", "#", "data:")):
                continue
            full_url = urljoin(base_url, href)
            if urlparse(full_url).scheme in ("http", "https"):
                links.append(full_url)
        return list(dict.fromkeys(links))

    def _html_to_clean_markdown(self, soup: BeautifulSoup) -> str:
        """Prunes noisy tags and converts HTML into dense readable text."""
        clone = BeautifulSoup(str(soup), "html.parser")
        for tag in clone(["script", "style", "noscript", "svg", "iframe"]):
            tag.decompose()
        body = clone.find("body") or clone
        text = body.get_text(separator="\n", strip=True)
        return re.sub(r"\n{3,}", "\n\n", text)
