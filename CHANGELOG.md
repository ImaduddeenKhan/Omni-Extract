# Changelog

All notable changes to **OmniExtract** are documented in this file.
Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and [Semantic Versioning](https://semver.org/).

## [0.2.0] - 2026-12-27

### Added
- **Unified Plugin Architecture** (`core/models.py`, `core/base.py`) with 14 auto-registered plugins across 6 niches (13/14 zero API keys).
- **Zero-Key Web Extractors** (`web_zero_key`, `web_feeds`): HTML tables, JSON-LD, OpenGraph/meta, contacts, links, RSS/Atom, and XML sitemaps.
- **Maps & Local Places** (`maps_places`): OpenStreetMap (Nominatim + Overpass, free no key) with optional BYOK Geoapify and Google Places providers.
- **Documents & OCR** (`documents`): PDF, DOCX, CSV/TSV, XLSX/XLS, JSON/JSONL, TXT/MD, and local image OCR (Tesseract optional).
- **Free Official API Connectors**: `github_api`, `itunes_apps`, `package_registry` (PyPI/npm), `site_tech_inspector`, `arxiv_papers`, `openalex_works`, `hacker_news`, `wikidata`, and `job_boards` (Greenhouse, Lever, Ashby).
- **Exporters**: CSV, JSONL, SQLite (`.db`), and timestamped run subdirectories.
- **Local Cache & History**: SQLite page cache (with TTL) and extraction run history (`core/cache.py`).
- **AI-Agent & Open-Source Kit**: `AGENTS.md`, `CLAUDE.md`, `.cursor/rules/omniextract.mdc`, `.github/copilot-instructions.md`, `llms.txt`, `llms-full.txt`, `skills/omniextract/SKILL.md`, `Dockerfile`, `docker-compose.yml`, GitHub Actions CI & release workflows, Dependabot, YAML issue forms, PR template, `CITATION.cff`, `SUPPORT.md`, and offline unit tests.

### Fixed
- Reused a single Crawl4AI browser session across `crawl_domain()` instead of restarting per page.
- Handled Crawl4AI `markdown` string, object, and legacy `markdown_v2` outputs safely.
- Fixed LLM provider routing so `ollama/llama3.2` never collides with Groq.
- Prevented UI/CLI API key overrides from mutating `os.environ`.
- Replaced silent 65k-char truncation with token-aware overlapping chunking.
- Replaced silent empty-list failure swallowing with explicit error reporting.
- Fixed Streamlit `st.session_state` persistence and empty-formats `st.columns(0)` crash.
- Closed SQLite connections explicitly via `contextlib.closing()` to prevent Windows `WinError 32` locks.
- Added `nest-asyncio` to optional dependencies and safe thread-pool fallback.

## [0.1.0] - Initial Release
- Original **Best Website Extractor Ever** prototype with Crawl4AI, LiteLLM, styled Excel export, Streamlit UI, and Rich CLI.
