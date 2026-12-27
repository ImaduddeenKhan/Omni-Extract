"""Built-in OmniExtract plugins — imported once to register every niche module."""

from __future__ import annotations

from core.base import registry

from .dev_apps import (
    GitHubExtractor,
    ITunesAppsExtractor,
    PackageRegistryExtractor,
    SiteTechInspector,
)
from .documents import DocumentsExtractor
from .jobs import PublicJobBoardsExtractor
from .maps_places import MapsPlacesExtractor
from .research import ArxivExtractor, HackerNewsExtractor, OpenAlexExtractor, WikidataExtractor
from .web_ai import AIWebsiteExtractor
from .web_zero_key import FeedSitemapExtractor, ZeroKeyWebExtractor

_REGISTERED = False


def register_builtin_extractors() -> None:
    """Idempotently registers all built-in extractor plugins."""
    global _REGISTERED
    if _REGISTERED:
        return
    for cls in (
        # Web & Content
        ZeroKeyWebExtractor,
        FeedSitemapExtractor,
        AIWebsiteExtractor,
        # Maps & Local Places
        MapsPlacesExtractor,
        # Documents & OCR
        DocumentsExtractor,
        # Apps & Developer
        GitHubExtractor,
        ITunesAppsExtractor,
        PackageRegistryExtractor,
        SiteTechInspector,
        # Research & Public Data
        ArxivExtractor,
        OpenAlexExtractor,
        HackerNewsExtractor,
        WikidataExtractor,
        # Jobs & Careers
        PublicJobBoardsExtractor,
    ):
        registry.register(cls())
    _REGISTERED = True


register_builtin_extractors()

__all__ = ["register_builtin_extractors", "registry"]
