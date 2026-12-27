"""Public ATS Job Board extractor: Greenhouse, Lever, and Ashby (100% free official JSON feeds)."""

from __future__ import annotations

import time
from typing import Any, Dict, List

import httpx
from bs4 import BeautifulSoup

from core.base import BaseExtractor, ProgressCallback
from core.config import Config
from core.models import ExtractionBundle, ExtractorCategory, ExtractorMeta, FieldSpec


def _plain_snippet(html_or_text: str, max_len: int = 300) -> str:
    if not html_or_text:
        return ""
    return BeautifulSoup(html_or_text, "html.parser").get_text(" ", strip=True)[:max_len]


def normalize_greenhouse_jobs(payload: Dict[str, Any], company: str) -> List[Dict[str, Any]]:
    rows = []
    for job in payload.get("jobs", []):
        depts = ", ".join(d.get("name", "") for d in (job.get("departments") or []))
        rows.append(
            {
                "company": company,
                "provider": "greenhouse",
                "title": job.get("title", ""),
                "department": depts,
                "location": (job.get("location") or {}).get("name", ""),
                "updated_at": job.get("updated_at", ""),
                "apply_url": job.get("absolute_url", ""),
                "description_snippet": _plain_snippet(job.get("content", "")),
            }
        )
    return rows


def normalize_lever_jobs(payload: List[Dict[str, Any]], company: str) -> List[Dict[str, Any]]:
    rows = []
    for job in payload:
        cats = job.get("categories") or {}
        rows.append(
            {
                "company": company,
                "provider": "lever",
                "title": job.get("text", ""),
                "department": cats.get("department") or cats.get("team") or "",
                "location": cats.get("location", ""),
                "commitment": cats.get("commitment", ""),
                "created_at": job.get("createdAt", ""),
                "apply_url": job.get("hostedUrl") or job.get("applyUrl", ""),
                "description_snippet": _plain_snippet(job.get("descriptionPlain") or job.get("description", "")),
            }
        )
    return rows


def normalize_ashby_jobs(payload: Dict[str, Any], company: str) -> List[Dict[str, Any]]:
    rows = []
    for job in payload.get("jobs", []):
        rows.append(
            {
                "company": company,
                "provider": "ashby",
                "title": job.get("title", ""),
                "department": job.get("department") or job.get("team") or "",
                "location": job.get("location", ""),
                "employment_type": job.get("employmentType", ""),
                "is_remote": job.get("isRemote", ""),
                "published_at": job.get("publishedAt", ""),
                "apply_url": job.get("jobUrl") or job.get("applyUrl", ""),
                "description_snippet": _plain_snippet(job.get("descriptionPlain") or job.get("descriptionHtml", "")),
            }
        )
    return rows


class PublicJobBoardsExtractor(BaseExtractor):
    """Fetches open roles from public Greenhouse, Lever, or Ashby JSON endpoints."""

    meta = ExtractorMeta(
        id="job_boards",
        name="Public Job Boards (Greenhouse / Lever / Ashby)",
        category=ExtractorCategory.JOBS,
        description="Extracts open job listings directly from companies' public Greenhouse, Lever, or Ashby JSON job-board feeds — fast, accurate, zero scraping, zero API keys.",
        icon="💼",
        requires_api_key=False,
        api_key_note="100% Free — official public ATS JSON feeds",
        tags=["jobs", "greenhouse", "lever", "ashby", "hiring", "free"],
        fields=[
            FieldSpec(
                name="provider",
                label="ATS Provider",
                field_type="select",
                default="greenhouse",
                options=["greenhouse", "lever", "ashby"],
            ),
            FieldSpec(
                name="company_slug",
                label="Company Board Slug",
                field_type="text",
                placeholder="e.g., stripe, databricks, figma, openai",
                required=True,
                help_text="The slug in boards.greenhouse.io/<slug>, jobs.lever.co/<slug>, or jobs.ashbyhq.com/<slug>.",
            ),
            FieldSpec(
                name="keyword_filter",
                label="Keyword Filter (Optional)",
                field_type="text",
                placeholder="e.g., python, senior, remote",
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
        provider = str(params.get("provider", "greenhouse")).strip().lower()
        slug = str(params.get("company_slug", "")).strip()
        keyword = str(params.get("keyword_filter", "")).strip().lower()
        if not slug:
            return ExtractionBundle(
                extractor_id=self.meta.id, source="", errors=["Please enter a company board slug."]
            )

        if progress_callback:
            progress_callback(f"Fetching {provider} jobs for '{slug}'...", 0.5)

        try:
            with httpx.Client(headers={"User-Agent": config.user_agent()}, follow_redirects=True, timeout=25.0) as client:
                if provider == "lever":
                    resp = client.get(f"https://api.lever.co/v0/postings/{slug}", params={"mode": "json"})
                    resp.raise_for_status()
                    rows = normalize_lever_jobs(resp.json(), slug)
                elif provider == "ashby":
                    resp = client.get(f"https://api.ashbyhq.com/posting-api/job-board/{slug}")
                    resp.raise_for_status()
                    rows = normalize_ashby_jobs(resp.json(), slug)
                else:
                    resp = client.get(
                        f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs",
                        params={"content": "true"},
                    )
                    resp.raise_for_status()
                    rows = normalize_greenhouse_jobs(resp.json(), slug)
        except Exception as exc:
            return ExtractionBundle(
                extractor_id=self.meta.id,
                source=f"{provider}:{slug}",
                errors=[f"Failed to fetch {provider} board '{slug}': {exc}"],
                elapsed_seconds=time.time() - start,
            )

        if keyword:
            rows = [
                r
                for r in rows
                if keyword in f"{r.get('title', '')} {r.get('department', '')} {r.get('location', '')} {r.get('description_snippet', '')}".lower()
            ]

        if progress_callback:
            progress_callback("Done!", 1.0)
        return ExtractionBundle(
            extractor_id=self.meta.id,
            source=f"{provider}:{slug}",
            datasets={"jobs": rows},
            elapsed_seconds=time.time() - start,
        )
