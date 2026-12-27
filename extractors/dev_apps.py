"""Developer, App & Tech-Stack extractors using official free APIs."""

from __future__ import annotations

import re
import time
from typing import Any, Dict, List
from urllib.parse import urlparse

import httpx
from bs4 import BeautifulSoup

from core.base import BaseExtractor, ProgressCallback
from core.config import Config
from core.models import ExtractionBundle, ExtractorCategory, ExtractorMeta, FieldSpec

TECH_SIGNATURES: Dict[str, tuple[str, str]] = {
    "Next.js": ("__next", "html"),
    "React": ("react-root", "html"),
    "Vue.js": ("data-v-", "html"),
    "Nuxt": ("__nuxt", "html"),
    "WordPress": ("wp-content", "html"),
    "Shopify": ("cdn.shopify.com", "html"),
    "Webflow": ("webflow", "html"),
    "Wix": ("wixstatic.com", "html"),
    "Tailwind CSS": ("tailwindcss", "html"),
    "Google Analytics / GTM": ("googletagmanager.com", "html"),
    "Cloudflare": ("cloudflare", "header:server"),
    "Vercel": ("vercel", "header:server"),
    "Netlify": ("netlify", "header:server"),
    "nginx": ("nginx", "header:server"),
    "Apache": ("apache", "header:server"),
}


class GitHubExtractor(BaseExtractor):
    """Extracts repositories, issues, or releases from GitHub's official REST API."""

    meta = ExtractorMeta(
        id="github_api",
        name="GitHub Repos, Issues & Releases",
        category=ExtractorCategory.DEV_APPS,
        description="Search GitHub repositories or inspect any owner/repo (metadata, recent issues, and releases). Works free without a key (optional GITHUB_TOKEN raises rate limit).",
        icon="🐙",
        requires_api_key=False,
        api_key_note="Free without a key (60 req/hr); optional GITHUB_TOKEN for 5,000 req/hr",
        tags=["github", "repos", "issues", "releases", "api", "free"],
        fields=[
            FieldSpec(
                name="mode",
                label="Mode",
                field_type="select",
                default="search_repos",
                options=["search_repos", "inspect_repo"],
            ),
            FieldSpec(
                name="query",
                label="Search Query or owner/repo",
                field_type="text",
                placeholder="e.g., web scraper language:python  OR  tiangolo/fastapi",
                required=True,
            ),
            FieldSpec(
                name="limit",
                label="Max Items",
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
        mode = str(params.get("mode", "search_repos")).strip()
        limit = max(1, min(100, int(params.get("limit", 25))))
        if not query:
            return ExtractionBundle(
                extractor_id=self.meta.id, source="", errors=["Please enter a query or owner/repo."]
            )

        headers = {
            "Accept": "application/vnd.github+json",
            "User-Agent": config.user_agent(),
        }
        if config.github_token:
            headers["Authorization"] = f"Bearer {config.github_token}"

        try:
            with httpx.Client(headers=headers, follow_redirects=True, timeout=20.0) as client:
                if mode == "inspect_repo" or (mode == "search_repos" and re.fullmatch(r"[\w.\-]+/[\w.\-]+", query)):
                    if progress_callback:
                        progress_callback(f"Inspecting GitHub repo {query}...", 0.35)
                    repo_resp = client.get(f"https://api.github.com/repos/{query}")
                    repo_resp.raise_for_status()
                    r = repo_resp.json()
                    repo_row = [self._normalize_repo(r)]

                    if progress_callback:
                        progress_callback("Fetching open issues & releases...", 0.7)
                    issues_resp = client.get(
                        f"https://api.github.com/repos/{query}/issues",
                        params={"state": "open", "per_page": min(limit, 50)},
                    )
                    issues_rows = []
                    if issues_resp.status_code == 200:
                        for it in issues_resp.json():
                            if "pull_request" in it:
                                continue
                            issues_rows.append(
                                {
                                    "number": it.get("number"),
                                    "title": it.get("title", ""),
                                    "author": (it.get("user") or {}).get("login", ""),
                                    "labels": ", ".join(lb.get("name", "") for lb in it.get("labels", [])),
                                    "comments": it.get("comments", 0),
                                    "created_at": it.get("created_at", ""),
                                    "url": it.get("html_url", ""),
                                }
                            )

                    rel_resp = client.get(
                        f"https://api.github.com/repos/{query}/releases",
                        params={"per_page": min(limit, 30)},
                    )
                    rel_rows = []
                    if rel_resp.status_code == 200:
                        for rel in rel_resp.json():
                            rel_rows.append(
                                {
                                    "tag": rel.get("tag_name", ""),
                                    "name": rel.get("name", ""),
                                    "published_at": rel.get("published_at", ""),
                                    "prerelease": rel.get("prerelease", False),
                                    "url": rel.get("html_url", ""),
                                }
                            )
                    datasets = {"repository": repo_row}
                    if issues_rows:
                        datasets["open_issues"] = issues_rows
                    if rel_rows:
                        datasets["releases"] = rel_rows
                else:
                    if progress_callback:
                        progress_callback(f"Searching GitHub for '{query}'...", 0.5)
                    resp = client.get(
                        "https://api.github.com/search/repositories",
                        params={"q": query, "sort": "stars", "per_page": limit},
                    )
                    resp.raise_for_status()
                    items = resp.json().get("items", [])
                    datasets = {"repositories": [self._normalize_repo(r) for r in items]}
        except Exception as exc:
            return ExtractionBundle(
                extractor_id=self.meta.id,
                source=query,
                errors=[f"GitHub API error: {exc}"],
                elapsed_seconds=time.time() - start,
            )

        if progress_callback:
            progress_callback("Done!", 1.0)

        return ExtractionBundle(
            extractor_id=self.meta.id,
            source=query,
            datasets=datasets,
            elapsed_seconds=time.time() - start,
        )

    @staticmethod
    def _normalize_repo(r: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "full_name": r.get("full_name", ""),
            "description": r.get("description") or "",
            "stars": r.get("stargazers_count", 0),
            "forks": r.get("forks_count", 0),
            "open_issues": r.get("open_issues_count", 0),
            "language": r.get("language") or "",
            "license": (r.get("license") or {}).get("spdx_id", ""),
            "topics": ", ".join(r.get("topics") or []),
            "updated_at": r.get("updated_at", ""),
            "homepage": r.get("homepage") or "",
            "url": r.get("html_url", ""),
        }


class ITunesAppsExtractor(BaseExtractor):
    """Searches iOS / macOS apps via Apple's free official iTunes Search API."""

    meta = ExtractorMeta(
        id="itunes_apps",
        name="App Store Search (iTunes API)",
        category=ExtractorCategory.DEV_APPS,
        description="Extracts iOS/macOS app metadata, ratings, prices, developers, and bundle IDs via Apple's official free iTunes Search API.",
        icon="📱",
        requires_api_key=False,
        api_key_note="100% Free — official public API, zero keys required",
        tags=["apps", "ios", "macos", "app-store", "itunes", "free"],
        fields=[
            FieldSpec(
                name="term",
                label="Search Keyword",
                field_type="text",
                placeholder="e.g., habit tracker or pdf scanner",
                required=True,
            ),
            FieldSpec(
                name="country",
                label="Store Country Code",
                field_type="text",
                default="us",
                placeholder="us, gb, in, de...",
            ),
            FieldSpec(
                name="limit",
                label="Max Apps",
                field_type="number",
                default=25,
                min_value=1,
                max_value=200,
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
        term = str(params.get("term", "")).strip()
        country = str(params.get("country", "us")).strip().lower() or "us"
        limit = max(1, min(200, int(params.get("limit", 25))))
        if not term:
            return ExtractionBundle(
                extractor_id=self.meta.id, source="", errors=["Please enter a search keyword."]
            )

        if progress_callback:
            progress_callback(f"Querying iTunes Search API for '{term}'...", 0.5)
        try:
            with httpx.Client(headers={"User-Agent": config.user_agent()}, follow_redirects=True, timeout=20.0) as client:
                resp = client.get(
                    "https://itunes.apple.com/search",
                    params={
                        "term": term,
                        "entity": "software",
                        "country": country,
                        "limit": limit,
                    },
                )
                resp.raise_for_status()
                results = resp.json().get("results", [])
        except Exception as exc:
            return ExtractionBundle(
                extractor_id=self.meta.id,
                source=term,
                errors=[f"iTunes Search API error: {exc}"],
                elapsed_seconds=time.time() - start,
            )

        rows = [
            {
                "name": app.get("trackName", ""),
                "developer": app.get("artistName", ""),
                "category": app.get("primaryGenreName", ""),
                "price": app.get("formattedPrice", app.get("price", "")),
                "rating": app.get("averageUserRating", ""),
                "rating_count": app.get("userRatingCount", 0),
                "version": app.get("version", ""),
                "bundle_id": app.get("bundleId", ""),
                "release_date": app.get("currentVersionReleaseDate", ""),
                "description": (app.get("description") or "")[:300],
                "store_url": app.get("trackViewUrl", ""),
            }
            for app in results
        ]

        if progress_callback:
            progress_callback("Done!", 1.0)
        return ExtractionBundle(
            extractor_id=self.meta.id,
            source=f"{term} ({country})",
            datasets={"apps": rows},
            elapsed_seconds=time.time() - start,
        )


class PackageRegistryExtractor(BaseExtractor):
    """Fetches metadata for PyPI and npm packages using official free JSON APIs."""

    meta = ExtractorMeta(
        id="package_registry",
        name="PyPI & npm Package Inspector",
        category=ExtractorCategory.DEV_APPS,
        description="Extracts version, license, summary, maintainers, homepage, and dependencies for one or more PyPI or npm packages.",
        icon="📦",
        requires_api_key=False,
        api_key_note="100% Free — official public registries",
        tags=["pypi", "npm", "packages", "dependencies", "free"],
        fields=[
            FieldSpec(
                name="registry",
                label="Registry",
                field_type="select",
                default="pypi",
                options=["pypi", "npm"],
            ),
            FieldSpec(
                name="packages",
                label="Package Names (comma-separated)",
                field_type="text",
                placeholder="e.g., httpx, pydantic, streamlit",
                required=True,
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
        registry_name = str(params.get("registry", "pypi")).strip().lower()
        raw_pkgs = str(params.get("packages", "")).strip()
        names = [p.strip() for p in raw_pkgs.split(",") if p.strip()]
        if not names:
            return ExtractionBundle(
                extractor_id=self.meta.id,
                source="",
                errors=["Provide at least one package name."],
            )

        rows: List[Dict[str, Any]] = []
        warnings: List[str] = []
        with httpx.Client(headers={"User-Agent": config.user_agent()}, follow_redirects=True, timeout=15.0) as client:
            for idx, pkg in enumerate(names, 1):
                if progress_callback:
                    progress_callback(f"Fetching {registry_name}:{pkg}...", idx / len(names))
                try:
                    if registry_name == "npm":
                        resp = client.get(f"https://registry.npmjs.org/{pkg}")
                        resp.raise_for_status()
                        data = resp.json()
                        latest = (data.get("dist-tags") or {}).get("latest", "")
                        latest_meta = (data.get("versions") or {}).get(latest, {})
                        rows.append(
                            {
                                "registry": "npm",
                                "name": data.get("name", pkg),
                                "latest_version": latest,
                                "license": str(data.get("license", "")),
                                "description": data.get("description", ""),
                                "homepage": data.get("homepage", ""),
                                "dependencies_count": len(latest_meta.get("dependencies") or {}),
                                "maintainers": ", ".join(
                                    m.get("name", "") for m in (data.get("maintainers") or [])
                                ),
                                "url": f"https://www.npmjs.com/package/{pkg}",
                            }
                        )
                    else:
                        resp = client.get(f"https://pypi.org/pypi/{pkg}/json")
                        resp.raise_for_status()
                        data = resp.json()
                        info = data.get("info") or {}
                        rows.append(
                            {
                                "registry": "pypi",
                                "name": info.get("name", pkg),
                                "latest_version": info.get("version", ""),
                                "license": info.get("license") or info.get("license_expression") or "",
                                "description": info.get("summary", ""),
                                "homepage": info.get("home_page") or (info.get("project_urls") or {}).get("Homepage", ""),
                                "requires_python": info.get("requires_python", ""),
                                "dependencies_count": len(info.get("requires_dist") or []),
                                "author": info.get("author") or info.get("author_email") or "",
                                "url": info.get("package_url", f"https://pypi.org/project/{pkg}/"),
                            }
                        )
                except Exception as exc:
                    warnings.append(f"Failed for '{pkg}': {exc}")

        errors = warnings.copy() if not rows and warnings else []
        return ExtractionBundle(
            extractor_id=self.meta.id,
            source=f"{registry_name}: {', '.join(names)}",
            datasets={"packages": rows} if rows else {},
            warnings=warnings,
            errors=errors,
            elapsed_seconds=time.time() - start,
        )


def detect_tech_from_response(html: str, headers: Dict[str, str]) -> List[Dict[str, Any]]:
    """Detects common CMS/frameworks/servers and key security headers from a public HTTP response."""
    lower_html = (html or "").lower()
    lower_headers = {k.lower(): v for k, v in headers.items()}
    detected: List[Dict[str, Any]] = []
    for tech, (needle, location) in TECH_SIGNATURES.items():
        matched = False
        if location == "html" and needle.lower() in lower_html:
            matched = True
        elif location.startswith("header:"):
            h_name = location.split(":", 1)[1].lower()
            if needle.lower() in lower_headers.get(h_name, "").lower():
                matched = True
        if matched:
            detected.append({"technology": tech, "evidence": location})

    soup = BeautifulSoup(html or "", "html.parser")
    gen = soup.find("meta", attrs={"name": re.compile("^generator$", re.I)})
    if gen and gen.get("content"):
        detected.append({"technology": str(gen["content"]), "evidence": "meta:generator"})
    return detected


class SiteTechInspector(BaseExtractor):
    """Inspects public HTTP headers, security headers, robots.txt, and basic tech stack."""

    meta = ExtractorMeta(
        id="site_tech_inspector",
        name="Website Tech & Headers Inspector",
        category=ExtractorCategory.DEV_APPS,
        description="Checks public HTTP response headers, security headers (HSTS, CSP, etc.), meta generators, robots.txt availability, and basic CMS/framework signatures.",
        icon="🔍",
        requires_api_key=False,
        api_key_note="100% Free — zero API keys required",
        tags=["tech-stack", "headers", "security", "robots", "seo", "free"],
        fields=[
            FieldSpec(
                name="url",
                label="Website URL",
                field_type="text",
                placeholder="https://example.com",
                required=True,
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
                extractor_id=self.meta.id, source="", errors=["Please enter a website URL."]
            )
        if not url.startswith(("http://", "https://")):
            url = "https://" + url

        if progress_callback:
            progress_callback(f"Inspecting {url}...", 0.4)
        try:
            with httpx.Client(
                headers={"User-Agent": config.user_agent()},
                follow_redirects=True,
                timeout=20.0,
            ) as client:
                resp = client.get(url)
                parsed = urlparse(str(resp.url))
                robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
                try:
                    robots_resp = client.get(robots_url)
                    robots_status = robots_resp.status_code
                except Exception:
                    robots_status = 0
        except Exception as exc:
            return ExtractionBundle(
                extractor_id=self.meta.id,
                source=url,
                errors=[f"Inspection failed: {exc}"],
                elapsed_seconds=time.time() - start,
            )

        headers_dict = dict(resp.headers)
        detected = detect_tech_from_response(resp.text, headers_dict)
        security_keys = [
            "strict-transport-security",
            "content-security-policy",
            "x-frame-options",
            "x-content-type-options",
            "referrer-policy",
            "permissions-policy",
        ]
        security_rows = [
            {
                "header": k,
                "present": k in {hk.lower() for hk in headers_dict},
                "value": resp.headers.get(k, ""),
            }
            for k in security_keys
        ]
        overview = [
            {
                "final_url": str(resp.url),
                "status_code": resp.status_code,
                "http_version": resp.http_version,
                "server": resp.headers.get("server", ""),
                "content_type": resp.headers.get("content-type", ""),
                "robots_txt_status": robots_status,
            }
        ]
        all_headers = [{"header": k, "value": v} for k, v in headers_dict.items()]

        if progress_callback:
            progress_callback("Done!", 1.0)
        return ExtractionBundle(
            extractor_id=self.meta.id,
            source=str(resp.url),
            datasets={
                "overview": overview,
                "detected_tech": detected or [{"technology": "(No common signatures matched)", "evidence": ""}],
                "security_headers": security_rows,
                "response_headers": all_headers,
            },
            elapsed_seconds=time.time() - start,
        )
