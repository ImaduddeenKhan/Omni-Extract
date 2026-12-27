"""OmniExtract Core Module."""

from .base import BaseExtractor, ExtractorRegistry, registry
from .cache import LocalCache
from .config import Config, detect_llm_provider
from .crawler import CrawlResult, WebCrawler, normalize_url
from .exporter import MultiFormatExporter
from .extractor import ExtractionResult, UniversalExtractor, run_async_safely
from .llm_engine import LLMExtractionError, UniversalLLMEngine, chunk_text, count_tokens
from .models import ExtractionBundle, ExtractorCategory, ExtractorMeta, FieldSpec
from .presets import TARGET_PRESETS, FeatureTarget

__all__ = [
    "BaseExtractor",
    "Config",
    "CrawlResult",
    "ExtractionBundle",
    "ExtractionResult",
    "ExtractorCategory",
    "ExtractorMeta",
    "ExtractorRegistry",
    "FeatureTarget",
    "FieldSpec",
    "LLMExtractionError",
    "LocalCache",
    "MultiFormatExporter",
    "TARGET_PRESETS",
    "UniversalExtractor",
    "UniversalLLMEngine",
    "WebCrawler",
    "chunk_text",
    "count_tokens",
    "detect_llm_provider",
    "normalize_url",
    "registry",
    "run_async_safely",
]
