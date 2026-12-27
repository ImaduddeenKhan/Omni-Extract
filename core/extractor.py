"""Universal AI extraction orchestrator: crawler, batched schemas, LLM engine, and exporters."""

from __future__ import annotations

import asyncio
import concurrent.futures
import logging
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set
from urllib.parse import urlparse

from .config import Config
from .crawler import CrawlResult, WebCrawler
from .exporter import MultiFormatExporter
from .llm_engine import UniversalLLMEngine
from .presets import TARGET_PRESETS, FeatureTarget, PageIndexRecord

logger = logging.getLogger("omniextract.orchestrator")


def run_async_safely(coro: Any) -> Any:
    """Runs an async coroutine safely whether or not an event loop is already running."""
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)

    # Active event loop present (e.g. Streamlit/Jupyter): prefer nest_asyncio if installed,
    # otherwise execute in a dedicated worker thread with its own loop.
    try:
        import nest_asyncio

        nest_asyncio.apply()
        return asyncio.get_event_loop().run_until_complete(coro)
    except Exception:
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            return pool.submit(asyncio.run, coro).result()


@dataclass
class ExtractionResult:
    """Consolidated result returned after AI website extraction."""

    website_url: str
    data: Dict[str, List[Dict[str, Any]]] = field(default_factory=dict)
    exported_files: List[Path] = field(default_factory=list)
    pages_crawled: List[CrawlResult] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    output_dir: Optional[Path] = None
    elapsed_seconds: float = 0.0
    summary: str = ""


class UniversalExtractor:
    """Modular, multi-target, multi-model AI website extraction engine."""

    def __init__(
        self,
        config: Optional[Config] = None,
        model: Optional[str] = None,
        output_dir: Optional[Path | str] = None,
    ):
        self.config = config or Config.load(output_dir=output_dir)
        if model:
            self.config.llm_model = model
        self.crawler = WebCrawler(self.config)
        self.llm_engine = UniversalLLMEngine(self.config)
        self.exporter = MultiFormatExporter(self.config.output_dir)

    async def extract_async(
        self,
        url: str,
        user_prompt: str = "",
        selected_features: Optional[List[FeatureTarget | str]] = None,
        max_pages: int = 1,
        export_formats: Optional[List[str]] = None,
        progress_callback: Optional[Callable[[str, float], None]] = None,
        batch_mode: bool = True,
        use_cache: bool = True,
        timestamped_output: bool = True,
    ) -> ExtractionResult:
        """Asynchronously extracts requested feature targets from ``url``."""
        start_time = time.time()
        warnings: List[str] = []
        errors: List[str] = []

        if not selected_features:
            selected_features = [
                FeatureTarget.PROVIDERS,
                FeatureTarget.FAQS,
                FeatureTarget.CATEGORIES,
                FeatureTarget.CUSTOM if user_prompt else FeatureTarget.PAGE_INDEX,
                FeatureTarget.PAGE_INDEX,
            ]

        features: List[FeatureTarget] = []
        for f in selected_features:
            if isinstance(f, FeatureTarget):
                features.append(f)
            elif isinstance(f, str) and f in FeatureTarget._value2member_map_:
                features.append(FeatureTarget(f))

        if not features:
            features = [FeatureTarget.CUSTOM, FeatureTarget.PAGE_INDEX]

        # Deduplicate preserving order
        features = list(dict.fromkeys(features))

        if export_formats is None:
            export_formats = ["master_excel", "json", "markdown"]

        # Step 1: Crawl
        if progress_callback:
            progress_callback(f"Crawling {url} (max {max_pages} page(s))...", 0.1)

        pages = await self.crawler.crawl_domain(
            start_url=url, max_pages=max_pages, use_cache=use_cache
        )
        if not pages:
            raise RuntimeError(f"Failed to crawl any content from {url}")

        for p in pages:
            if p.error:
                warnings.append(f"{p.url}: {p.error}")

        usable_pages = [p for p in pages if p.markdown.strip() and not p.challenge_detected]
        if not usable_pages:
            errors.extend(p.error or f"No usable text from {p.url}" for p in pages)
            if not errors:
                errors.append(f"No readable content extracted from {url}.")

        if progress_callback:
            progress_callback(f"Crawled {len(pages)} page(s). Preparing content...", 0.3)

        combined_markdown = "\n\n---\n\n".join(
            [f"# Page: {p.title} ({p.url})\n\n{p.markdown}" for p in usable_pages]
        )

        extracted_data: Dict[str, List[Dict[str, Any]]] = {}
        llm_features = [f for f in features if f != FeatureTarget.PAGE_INDEX]

        if FeatureTarget.PAGE_INDEX in features:
            extracted_data[FeatureTarget.PAGE_INDEX.value] = [
                PageIndexRecord(
                    url=p.url,
                    title=p.title,
                    status_code=p.status_code,
                    word_count=p.word_count,
                    content_summary=(p.markdown[:250].replace("\n", " ") + "...")
                    if p.markdown
                    else (p.error or ""),
                    discovered_links_count=len(p.discovered_links),
                ).model_dump()
                for p in pages
            ]

        # Step 2: Run LLM extraction (single batched pass per chunk by default)
        if llm_features and usable_pages:
            if batch_mode and len(llm_features) > 1:
                if progress_callback:
                    progress_callback(
                        f"Extracting {len(llm_features)} target(s) in batched mode with {self.config.llm_model}...",
                        0.55,
                    )
                target_specs = {}
                for feature in llm_features:
                    preset = TARGET_PRESETS[feature]
                    instruction = preset["prompt_instruction"]
                    if feature == FeatureTarget.CUSTOM and user_prompt:
                        instruction = f"User Request: {user_prompt}\nExtract all relevant entities matching this request."
                    item_schema = self._extract_item_schema(preset["model"])
                    target_specs[feature.value] = (instruction, item_schema)

                raw_batch, batch_errors = self.llm_engine.extract_batch_raw(
                    text_content=combined_markdown,
                    target_schemas=target_specs,
                    source_url=url,
                )
                errors.extend(batch_errors)

                for feature in llm_features:
                    items = raw_batch.get(feature.value, [])
                    extracted_data[feature.value] = self._deduplicate_items(items, feature)
            else:
                total = len(llm_features)
                for idx, feature in enumerate(llm_features, 1):
                    preset = TARGET_PRESETS[feature]
                    if progress_callback:
                        frac = 0.3 + (idx / max(1, total)) * 0.5
                        progress_callback(
                            f"Extracting {preset['title']} using {self.config.llm_model}...", frac
                        )
                    instruction = preset["prompt_instruction"]
                    if feature == FeatureTarget.CUSTOM and user_prompt:
                        instruction = f"User Request: {user_prompt}\nExtract all relevant entities matching this request."
                    outcome = self.llm_engine.extract_structured_with_meta(
                        text_content=combined_markdown,
                        target_schema=preset["model"],
                        instruction_prompt=instruction,
                        source_url=url,
                    )
                    if outcome.errors:
                        errors.extend(f"{feature.value}: {e}" for e in outcome.errors)
                    items = [item.model_dump() for item in getattr(outcome.data, "items", [])]
                    extracted_data[feature.value] = self._deduplicate_items(items, feature)

        # Step 3: Export Artifacts (timestamped subdir by default)
        if progress_callback:
            progress_callback("Generating output artifacts...", 0.9)

        host = urlparse(url).netloc or "web_ai"
        run_dir, generated_files = self.exporter.export_all_requested(
            extracted_data=extracted_data,
            export_formats=export_formats,
            source=url,
            run_prefix=f"web_ai_{host}",
            use_timestamped_dir=timestamped_output,
        )

        elapsed = time.time() - start_time
        if progress_callback:
            status = "Complete with errors" if errors else "Complete!"
            progress_callback(
                f"{status} Extracted {sum(len(v) for v in extracted_data.values())} record(s) in {elapsed:.1f}s.",
                1.0,
            )

        summary_lines = [f"Extraction finished for {url} in {elapsed:.1f}s:"]
        for k, v in extracted_data.items():
            title = (
                TARGET_PRESETS[FeatureTarget(k)]["title"]
                if k in FeatureTarget._value2member_map_
                else k
            )
            summary_lines.append(f"- {title}: {len(v)} item(s)")
        for w in warnings:
            summary_lines.append(f"! Warning: {w}")
        for err in errors:
            summary_lines.append(f"x Error: {err}")

        return ExtractionResult(
            website_url=url,
            data=extracted_data,
            exported_files=generated_files,
            pages_crawled=pages,
            warnings=warnings,
            errors=errors,
            output_dir=run_dir,
            elapsed_seconds=elapsed,
            summary="\n".join(summary_lines),
        )

    def extract(
        self,
        url: str,
        user_prompt: str = "",
        selected_features: Optional[List[FeatureTarget | str]] = None,
        max_pages: int = 1,
        export_formats: Optional[List[str]] = None,
        progress_callback: Optional[Callable[[str, float], None]] = None,
        batch_mode: bool = True,
        use_cache: bool = True,
        timestamped_output: bool = True,
    ) -> ExtractionResult:
        """Synchronous wrapper for ``extract_async``."""
        return run_async_safely(
            self.extract_async(
                url=url,
                user_prompt=user_prompt,
                selected_features=selected_features,
                max_pages=max_pages,
                export_formats=export_formats,
                progress_callback=progress_callback,
                batch_mode=batch_mode,
                use_cache=use_cache,
                timestamped_output=timestamped_output,
            )
        )

    @staticmethod
    def _extract_item_schema(list_model: Any) -> dict[str, Any]:
        schema = list_model.model_json_schema()
        defs = schema.get("$defs", {})
        items_prop = schema.get("properties", {}).get("items", {}).get("items", {})
        ref = items_prop.get("$ref", "")
        if ref.startswith("#/$defs/"):
            return defs.get(ref.split("/")[-1], schema)
        return items_prop or schema

    def _deduplicate_items(
        self, items: List[Dict[str, Any]], feature: FeatureTarget
    ) -> List[Dict[str, Any]]:
        """Deduplicates items based on primary identifying field."""
        seen: Set[str] = set()
        deduped = []
        key_field = "name"
        if feature == FeatureTarget.FAQS:
            key_field = "question"
        elif feature == FeatureTarget.PRICING:
            key_field = "plan_name"
        elif feature == FeatureTarget.CONTACTS:
            key_field = "branch_or_department_name"
        elif feature == FeatureTarget.CUSTOM:
            key_field = "title"
        elif feature == FeatureTarget.REVIEWS:
            key_field = "comment"

        for item in items:
            val = str(item.get(key_field, "")).strip().lower()
            if not val:
                deduped.append(item)
                continue
            if val not in seen:
                seen.add(val)
                deduped.append(item)
        return deduped
