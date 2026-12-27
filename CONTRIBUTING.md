# Contributing to OmniExtract

Thanks for your interest in contributing! OmniExtract aims to stay **easy to install**, **free-API-first**, and **respectful of target sites and platform terms**.

## Local Setup

```bash
git clone <your-fork-url>
cd BEST-WEBSITE-EXTRACTOR-EVER
python -m venv .venv
source .venv/bin/activate   # Windows PowerShell: .\.venv\Scripts\Activate.ps1
pip install -e ".[docs,dev]"
```

Run checks before opening a PR:

```bash
ruff check core extractors app.py cli.py tests
pytest -v
# or without pytest:
python -m unittest discover -s tests -v
```

## Adding a New Extractor Plugin

1. Create or update a module under `extractors/`.
2. Subclass `core.base.BaseExtractor`.
3. Define `meta = ExtractorMeta(...)` with clear `id`, `category`, `requires_api_key`, `api_key_note`, and `fields`.
   - The Streamlit UI and CLI automatically render forms and help text from `FieldSpec`.
4. Implement `run(params, config, progress_callback) -> ExtractionBundle`.
   - Always report failures in `bundle.errors` (never silently return empty success on error).
5. Register the plugin inside `extractors/__init__.py`.
6. Add mocked unit tests in `tests/` (CI runs offline without hitting live external APIs).

## Scope & Responsible Use Guidelines

- Prefer official public APIs, RSS/Atom feeds, sitemaps, and open datasets over scraping.
- Do **not** submit CAPTCHA-breaking, anti-bot bypass, or credential-stuffing features.
- Keep default crawlers polite (`robots.txt` awareness, rate limiting, clear `User-Agent`, caching).
