# AGENTS.md — Instructions for AI Coding Agents

> Machine-readable guide for Claude Code, Cursor, Antigravity, GitHub Copilot, Codex, Windsurf, Aider, and other coding agents working on **OmniExtract**.

## Project Summary
OmniExtract is a modular, free-API-first Python data extractor with 14 built-in plugins across 6 niches (`Web`, `Maps`, `Documents`, `Apps & Dev`, `Research`, `Jobs`), a Streamlit UI (`app.py`), a Typer CLI (`cli.py`), and multi-format exporters (`xlsx`, `csv`, `json`, `jsonl`, `sqlite`, `md`).

## Exact Setup, Run, Lint & Test Commands

```bash
# Install core + document extractors (editable)
pip install -e ".[docs]"

# Optional extras (only install if needed)
pip install -e ".[browser]"   # crawl4ai + playwright (then: playwright install chromium)
pip install -e ".[ai]"        # litellm + tiktoken (BYO LLM key or local Ollama)
pip install -e ".[ocr]"       # Pillow + pytesseract
pip install -e ".[dev]"       # pytest, pytest-asyncio, ruff

# Run the local Web UI
streamlit run app.py

# CLI commands (after `pip install -e .`)
omniextract list
omniextract doctor
omniextract run web_zero_key -p url=https://example.com -f master_excel,csv,json

# Lint & test (CI runs both)
ruff check core extractors app.py cli.py tests
pytest -v
# Zero-dependency fallback when pytest is not installed:
python -m unittest discover -s tests -v
```

## Architecture Map
- `core/config.py`: `Config` dataclass, `detect_llm_provider()`, API key routing (never mutate `os.environ`).
- `core/models.py`: `ExtractorCategory`, `FieldSpec`, `ExtractorMeta`, `ExtractionBundle`.
- `core/base.py`: `BaseExtractor` ABC and global `registry` (`ExtractorRegistry`).
- `core/cache.py`: `LocalCache` (SQLite page cache + run history).
- `core/crawler.py`: `WebCrawler` (reused Crawl4AI session, HTTP fallback, `robots.txt`, rate limit, caching).
- `core/llm_engine.py`: `UniversalLLMEngine` (token-aware chunking, explicit errors, batched extraction).
- `core/exporter.py`: `MultiFormatExporter` (styled `.xlsx`, `.csv`, `.json`, `.jsonl`, `.db`, `.md`).
- `extractors/`: 14 plugins auto-registered in `extractors/__init__.py`.
- `app.py`: Unified Streamlit UI (auto-renders forms from `FieldSpec`, stores results in `st.session_state`).
- `cli.py`: Typer + Rich CLI wrapping the same `registry` (`list`, `run`, `doctor`, `ui`, `mcp`).
- `mcp_server.py`: Zero-dependency MCP JSON-RPC 2.0 stdio server exposing all 14 plugins as native tools (`omniextract mcp` / `omniextract-mcp`).
- `tests/`: Offline unit tests using `unittest.TestCase` (compatible with both `pytest` and `unittest`).

## How to Add a New Extractor Plugin
1. Subclass `core.base.BaseExtractor` inside `extractors/<module>.py`.
2. Define `meta = ExtractorMeta(id=..., name=..., category=..., fields=[FieldSpec(...)], requires_api_key=..., api_key_note=...)`.
3. Implement `run(self, params, config, progress_callback=None) -> ExtractionBundle`.
4. Register an instance inside `extractors/__init__.py` (`register_builtin_extractors()`).
5. Add offline mocked unit tests in `tests/` (never hit live external APIs in tests).
6. Update the plugin table in `README.md` and `llms-full.txt`.

## Non-Obvious Gotchas (Read Before Editing)
- **Windows SQLite locking:** Always wrap `sqlite3.connect(...)` in `contextlib.closing(...)` and call `conn.commit()`. Leaving handles open causes `WinError 32`.
- **LLM provider detection:** Check explicit `provider/` prefix first (`ollama/llama3.2` must NOT match Groq just because it contains `"llama"`).
- **No silent errors:** Return failures in `ExtractionBundle.errors` (or raise `LLMExtractionError`). Never swallow exceptions and report empty success.
- **No `os.environ` mutation:** Use `config.set_api_key_for_model(model, key)` for UI/CLI overrides.
- **Crawl4AI version compatibility:** Always use `core.crawler.extract_markdown_text()` (handles `str`, object `markdown`, and legacy `markdown_v2`).
- **Safe XML parsing:** Use `defusedxml.ElementTree` when installed (with stdlib fallback).
- **Cross-platform tests:** Write tests with `unittest.TestCase` so they pass under both `pytest` and stdlib `python -m unittest`.

## Scope & Safety Rules (Strict)
- Prefer free, official public APIs, RSS/Atom, sitemaps, and open datasets over scraping.
- Do **not** add CAPTCHA-solving, CAPTCHA-breaking, or anti-bot bypass code.
- Keep `robots.txt` awareness, rate limiting, and polite `User-Agent` defaults enabled.
