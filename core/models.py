"""Unified data models shared by all OmniExtract plugins and exporters."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional


class ExtractorCategory(str, Enum):
    """High-level niche classification shown in the UI and CLI."""

    WEB = "Web & Content"
    MAPS = "Maps & Local Places"
    DOCUMENTS = "Documents & OCR"
    DEV_APPS = "Apps & Developer"
    RESEARCH = "Research & Public Data"
    JOBS = "Jobs & Careers"


@dataclass
class FieldSpec:
    """Declarative input field schema so the UI and CLI auto-render plugin forms."""

    name: str
    label: str
    field_type: Literal["text", "textarea", "number", "select", "checkbox", "file"] = "text"
    default: Any = ""
    placeholder: str = ""
    help_text: str = ""
    required: bool = False
    options: List[str] = field(default_factory=list)
    min_value: Optional[float] = None
    max_value: Optional[float] = None


@dataclass
class ExtractorMeta:
    """Metadata describing an extractor plugin."""

    id: str
    name: str
    category: ExtractorCategory
    description: str
    icon: str = "📦"
    requires_api_key: bool = False
    api_key_note: str = "100% Free — no API key required"
    fields: List[FieldSpec] = field(default_factory=list)
    tags: List[str] = field(default_factory=list)


@dataclass
class ExtractionBundle:
    """Standardized output produced by every extractor plugin."""

    extractor_id: str
    source: str
    datasets: Dict[str, List[Dict[str, Any]]] = field(default_factory=dict)
    warnings: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    exported_files: List[Path] = field(default_factory=list)
    elapsed_seconds: float = 0.0
    created_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat(timespec="seconds")
    )

    @property
    def total_records(self) -> int:
        return sum(len(rows) for rows in self.datasets.values())

    @property
    def ok(self) -> bool:
        """True if extraction produced no fatal errors (even if 0 records matched)."""
        return len(self.errors) == 0

    def summary(self) -> str:
        lines = [
            f"[{self.extractor_id}] Source: {self.source} ({self.elapsed_seconds:.2f}s)",
            f"Total records: {self.total_records}",
        ]
        for sheet, rows in self.datasets.items():
            lines.append(f"  - {sheet}: {len(rows)} row(s)")
        for warn in self.warnings:
            lines.append(f"  ! Warning: {warn}")
        for err in self.errors:
            lines.append(f"  x Error: {err}")
        return "\n".join(lines)
