"""Base extractor contract and plugin registry."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Callable, Dict, List, Optional

from .config import Config
from .models import ExtractionBundle, ExtractorCategory, ExtractorMeta

ProgressCallback = Optional[Callable[[str, float], None]]


class BaseExtractor(ABC):
    """Contract every niche extractor plugin must implement."""

    meta: ExtractorMeta

    @abstractmethod
    def run(
        self,
        params: Dict[str, Any],
        config: Config,
        progress_callback: ProgressCallback = None,
    ) -> ExtractionBundle:
        """Executes the extractor and returns a normalized ExtractionBundle."""


class ExtractorRegistry:
    """Thread-safe in-memory registry of available extractor plugins."""

    def __init__(self) -> None:
        self._plugins: Dict[str, BaseExtractor] = {}

    def register(self, plugin: BaseExtractor) -> BaseExtractor:
        plugin_id = plugin.meta.id
        self._plugins[plugin_id] = plugin
        return plugin

    def get(self, plugin_id: str) -> BaseExtractor:
        if plugin_id not in self._plugins:
            raise KeyError(
                f"Unknown extractor '{plugin_id}'. Available: {', '.join(sorted(self._plugins))}"
            )
        return self._plugins[plugin_id]

    def list_all(self) -> List[BaseExtractor]:
        return list(self._plugins.values())

    def list_by_category(self) -> Dict[ExtractorCategory, List[BaseExtractor]]:
        grouped: Dict[ExtractorCategory, List[BaseExtractor]] = {}
        for plugin in self._plugins.values():
            grouped.setdefault(plugin.meta.category, []).append(plugin)
        return grouped

    def ids(self) -> List[str]:
        return list(self._plugins.keys())


registry = ExtractorRegistry()
