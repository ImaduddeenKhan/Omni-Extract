"""Configuration settings for OmniExtract."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

# Load .env if present without overriding already-exported env vars
load_dotenv(override=False)

ROOT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT_DIR = ROOT_DIR / "output"
DEFAULT_CACHE_DIR = ROOT_DIR / ".omniextract_cache"

# Canonical mapping from provider prefix / keyword -> env key names
PROVIDER_KEY_ENV_MAP: dict[str, tuple[str, ...]] = {
    "gemini": ("GEMINI_API_KEY", "GOOGLE_API_KEY"),
    "google": ("GEMINI_API_KEY", "GOOGLE_API_KEY"),
    "openai": ("OPENAI_API_KEY",),
    "gpt": ("OPENAI_API_KEY",),
    "anthropic": ("ANTHROPIC_API_KEY",),
    "claude": ("ANTHROPIC_API_KEY",),
    "groq": ("GROQ_API_KEY",),
    "deepseek": ("DEEPSEEK_API_KEY",),
    "openrouter": ("OPENROUTER_API_KEY",),
}


def detect_llm_provider(model: str) -> str:
    """Identifies the canonical LLM provider from a LiteLLM model string.

    Checks the explicit ``provider/model`` prefix first so models like
    ``ollama/llama3.2`` are never confused with Groq.
    """
    m = (model or "").strip().lower()
    if "/" in m:
        prefix = m.split("/", 1)[0]
        if prefix in ("ollama", "ollama_chat", "lm_studio", "local"):
            return "ollama"
        if prefix in PROVIDER_KEY_ENV_MAP:
            return prefix
    if m.startswith(("gpt-", "o1-", "o3-", "o4-")):
        return "openai"
    if m.startswith("claude-"):
        return "anthropic"
    if m.startswith("gemini-"):
        return "gemini"
    if m.startswith("deepseek-"):
        return "deepseek"
    if "ollama" in m:
        return "ollama"
    return "unknown"


@dataclass
class Config:
    """Global configuration settings."""

    # LLM settings
    llm_model: str = field(
        default_factory=lambda: os.getenv("EXTRACTOR_LLM_MODEL", "gemini/gemini-2.5-flash")
    )
    gemini_api_key: str | None = field(
        default_factory=lambda: os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    )
    openai_api_key: str | None = field(default_factory=lambda: os.getenv("OPENAI_API_KEY"))
    anthropic_api_key: str | None = field(default_factory=lambda: os.getenv("ANTHROPIC_API_KEY"))
    groq_api_key: str | None = field(default_factory=lambda: os.getenv("GROQ_API_KEY"))
    deepseek_api_key: str | None = field(default_factory=lambda: os.getenv("DEEPSEEK_API_KEY"))
    openrouter_api_key: str | None = field(default_factory=lambda: os.getenv("OPENROUTER_API_KEY"))
    ollama_base_url: str = field(
        default_factory=lambda: os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    )

    # Optional third-party API keys (free extractors work without these)
    github_token: str | None = field(default_factory=lambda: os.getenv("GITHUB_TOKEN") or None)
    google_places_api_key: str | None = field(
        default_factory=lambda: os.getenv("GOOGLE_PLACES_API_KEY") or None
    )
    geoapify_api_key: str | None = field(
        default_factory=lambda: os.getenv("GEOAPIFY_API_KEY") or None
    )
    contact_email: str = field(default_factory=lambda: os.getenv("CONTACT_EMAIL", ""))

    # Crawler settings (consistent across .env.example and code)
    crawler_headless: bool = field(
        default_factory=lambda: os.getenv("CRAWLER_HEADLESS", "true").lower()
        in ("true", "1", "yes")
    )
    crawler_timeout_ms: int = field(
        default_factory=lambda: int(os.getenv("CRAWLER_TIMEOUT", "45000"))
    )
    crawler_auto_scroll: bool = field(
        default_factory=lambda: os.getenv("CRAWLER_AUTO_SCROLL", "true").lower()
        in ("true", "1", "yes")
    )
    crawler_respect_robots: bool = field(
        default_factory=lambda: os.getenv("CRAWLER_RESPECT_ROBOTS", "true").lower()
        in ("true", "1", "yes")
    )
    crawler_rate_limit_seconds: float = field(
        default_factory=lambda: float(os.getenv("CRAWLER_RATE_LIMIT_SECONDS", "0.5"))
    )
    max_pages_default: int = field(default_factory=lambda: int(os.getenv("MAX_PAGES_DEFAULT", "1")))
    enable_cache: bool = field(
        default_factory=lambda: os.getenv("ENABLE_CACHE", "true").lower() in ("true", "1", "yes")
    )

    # Directories
    output_dir: Path = field(default_factory=lambda: DEFAULT_OUTPUT_DIR)
    cache_dir: Path = field(default_factory=lambda: DEFAULT_CACHE_DIR)

    @classmethod
    def load(
        cls,
        output_dir: Path | str | None = None,
        cache_dir: Path | str | None = None,
    ) -> "Config":
        cfg = cls()
        if output_dir:
            cfg.output_dir = Path(output_dir)
        if cache_dir:
            cfg.cache_dir = Path(cache_dir)
        cfg.output_dir.mkdir(parents=True, exist_ok=True)
        if cfg.enable_cache:
            cfg.cache_dir.mkdir(parents=True, exist_ok=True)
        return cfg

    def get_provider(self, model: str | None = None) -> str:
        return detect_llm_provider(model or self.llm_model)

    def get_active_api_key(self, model: str | None = None) -> str | None:
        """Returns the matching API key for ``model``, or None for local Ollama / missing key."""
        provider = self.get_provider(model)
        if provider == "ollama":
            return None
        mapping = {
            "gemini": self.gemini_api_key,
            "google": self.gemini_api_key,
            "openai": self.openai_api_key,
            "gpt": self.openai_api_key,
            "anthropic": self.anthropic_api_key,
            "claude": self.anthropic_api_key,
            "groq": self.groq_api_key,
            "deepseek": self.deepseek_api_key,
            "openrouter": self.openrouter_api_key,
        }
        key = mapping.get(provider)
        if key and key.strip():
            return key.strip()
        for env_name in PROVIDER_KEY_ENV_MAP.get(provider, ()):
            env_val = os.getenv(env_name)
            if env_val and env_val.strip():
                return env_val.strip()
        return None

    def set_api_key_for_model(self, model: str, api_key: str) -> None:
        """Sets the API key in-memory on this Config instance without mutating os.environ."""
        cleaned = (api_key or "").strip()
        if not cleaned:
            return
        provider = self.get_provider(model)
        if provider in ("gemini", "google"):
            self.gemini_api_key = cleaned
        elif provider in ("openai", "gpt"):
            self.openai_api_key = cleaned
        elif provider in ("anthropic", "claude"):
            self.anthropic_api_key = cleaned
        elif provider == "groq":
            self.groq_api_key = cleaned
        elif provider == "deepseek":
            self.deepseek_api_key = cleaned
        elif provider == "openrouter":
            self.openrouter_api_key = cleaned

    def has_any_llm_key(self) -> bool:
        return any(
            bool(k and k.strip())
            for k in (
                self.gemini_api_key,
                self.openai_api_key,
                self.anthropic_api_key,
                self.groq_api_key,
                self.deepseek_api_key,
                self.openrouter_api_key,
            )
        )

    def user_agent(self) -> str:
        """Polite User-Agent string suitable for open APIs (Nominatim, OpenAlex, etc.)."""
        contact = (
            f" ({self.contact_email})"
            if self.contact_email
            else " (https://github.com/ImaduddeenKhan/Omni-Extract)"
        )
        return f"OmniExtract/0.2{contact}"
