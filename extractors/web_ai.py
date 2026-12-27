"""Plugin wrapper for the AI-powered UniversalExtractor."""

from __future__ import annotations

from typing import Any, Dict

from core.base import BaseExtractor, ProgressCallback
from core.config import Config
from core.extractor import UniversalExtractor
from core.models import ExtractionBundle, ExtractorCategory, ExtractorMeta, FieldSpec
from core.presets import TARGET_PRESETS, FeatureTarget


class AIWebsiteExtractor(BaseExtractor):
    """Wraps UniversalExtractor (LLM + Pydantic schemas) into the unified plugin registry."""

    meta = ExtractorMeta(
        id="web_ai",
        name="AI Structured Website Extractor",
        category=ExtractorCategory.WEB,
        description="Extracts entities, FAQs, pricing, categories, contacts, reviews, or custom prompt fields using any LLM (Gemini, OpenAI, Groq, Claude, DeepSeek, or 100% free local Ollama).",
        icon="🤖",
        requires_api_key=True,
        api_key_note="Requires an LLM API key — or use local Ollama for $0",
        tags=["ai", "llm", "faqs", "pricing", "entities", "ollama"],
        fields=[
            FieldSpec(
                name="url",
                label="Website URL",
                field_type="text",
                placeholder="https://example.com",
                required=True,
            ),
            FieldSpec(
                name="user_prompt",
                label="Custom Instructions (Optional)",
                field_type="textarea",
                placeholder="Extract all product names, specs, prices, and stock status...",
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
                name="batch_mode",
                label="Batch all selected targets into 1 LLM pass per chunk (saves tokens)",
                field_type="checkbox",
                default=True,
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
        url = str(params.get("url", "")).strip()
        if not url:
            return ExtractionBundle(
                extractor_id=self.meta.id,
                source="",
                errors=["Please provide a website URL."],
            )
        if not url.startswith(("http://", "https://")):
            url = "https://" + url

        selected_features = params.get("selected_features") or [
            k for k, v in TARGET_PRESETS.items() if v.get("default_enabled")
        ]
        # Allow comma-separated strings from CLI
        if isinstance(selected_features, str):
            selected_features = [
                FeatureTarget(s.strip())
                for s in selected_features.split(",")
                if s.strip() in FeatureTarget._value2member_map_
            ]

        extractor = UniversalExtractor(config=config)
        res = extractor.extract(
            url=url,
            user_prompt=str(params.get("user_prompt", "")),
            selected_features=selected_features,
            max_pages=max(1, int(params.get("max_pages", 1))),
            export_formats=[],  # Unified UI / CLI handles exports cleanly
            progress_callback=progress_callback,
            batch_mode=bool(params.get("batch_mode", True)),
            use_cache=bool(params.get("use_cache", True)),
            timestamped_output=True,
        )
        return ExtractionBundle(
            extractor_id=self.meta.id,
            source=url,
            datasets=res.data,
            warnings=res.warnings,
            errors=res.errors,
            metadata={"pages_crawled": len(res.pages_crawled), "model": config.llm_model},
            elapsed_seconds=res.elapsed_seconds,
        )
