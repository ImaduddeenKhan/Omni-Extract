# OmniExtract — Open-Source Launch Checklist

A living checklist tracking everything completed and the final steps before public launch.
**Final step (last item):** capture the full demo video, GIF, and screenshots once all remaining features are finished.

---

## Completed Foundation
- [x] **Core Stabilization (Phase 0)**
  - [x] Git repository initialized (`.git/`) with clean `.gitignore`
  - [x] `pyproject.toml` with optional extras (`[browser]`, `[ai]`, `[docs]`, `[ocr]`, `[all]`, `[dev]`)
  - [x] Fixed `ollama/llama3.2` vs Groq provider routing & in-memory API key handling
  - [x] Single reused Crawl4AI session, Crawl4AI markdown compatibility, `robots.txt`, rate limiting, URL normalization
  - [x] Token-aware chunking + explicit errors + batched multi-target LLM mode
  - [x] Local SQLite cache & run history with Windows-safe `contextlib.closing()`
- [x] **Plugin Architecture & 14 Built-in Extractors (Phases 1–4)**
  - [x] `BaseExtractor`, `ExtractorMeta`, `FieldSpec`, `ExtractionBundle`, global `registry`
  - [x] Zero-key Web (`web_zero_key`, `web_feeds`) + AI Web (`web_ai`)
  - [x] Maps & Local Places (`maps_places` — free OpenStreetMap + optional BYOK Geoapify / Google Places)
  - [x] Documents & OCR (`documents` — PDF, DOCX, CSV/TSV, XLSX/XLS, JSON/JSONL, TXT/MD, image OCR)
  - [x] Dev & Apps (`github_api`, `itunes_apps`, `package_registry`, `site_tech_inspector`)
  - [x] Research (`arxiv_papers`, `openalex_works`, `hacker_news`, `wikidata`)
  - [x] Jobs (`job_boards` — Greenhouse, Lever, Ashby public JSON feeds)
- [x] **Unified UI, CLI & Multi-Format Exports**
  - [x] Upgraded Streamlit dashboard (`app.py`) with niche sidebar, `st.session_state`, file upload, History & Plugin Catalog tabs
  - [x] Typer + Rich CLI (`cli.py`: `list`, `run`, `doctor`, `ui`)
  - [x] Exporters: styled Excel (`.xlsx`), individual `.xlsx`, CSV, JSON, JSONL, SQLite (`.db`), Markdown KB (`.md`) in timestamped folders
- [x] **Open-Source Community & AI-Agent Kit (Phase 5)**
  - [x] `AGENTS.md`, `CLAUDE.md`, `.cursor/rules/omniextract.mdc`, `.github/copilot-instructions.md`
  - [x] `llms.txt`, `llms-full.txt`, `skills/omniextract/SKILL.md`
  - [x] Interactive YAML issue forms, PR template, Dependabot, CI & Release workflows, `CODE_OF_CONDUCT.md`, `SECURITY.md`, `CONTRIBUTING.md`, `SUPPORT.md`, `CHANGELOG.md`, `CITATION.cff`, `.editorconfig`
  - [x] `Dockerfile`, `docker-compose.yml`, `assets/banner.svg`, upgraded `README.md`
  - [x] Offline unit tests (`python -m unittest discover -s tests -v`: 20/20 passing)

---

## Remaining Before Final Recording
- [x] **Optional Extras Smoke Test:** Installed `.[docs,dev]` editable and verified:
  - [x] `ruff check core extractors app.py cli.py mcp_server.py tests` (`All checks passed!`)
  - [x] `pytest -v` (`25 passed`, 0 warnings)
  - [x] `omniextract doctor` & `omniextract list` (all 14 plugins rendered cleanly)
- [x] **Zero-Dependency MCP Server:** Built [`mcp_server.py`](mcp_server.py) (`omniextract mcp` / `omniextract-mcp`), exposing `list_extractors` + all 14 `extract_<id>` tools; verified via unit tests and live JSON-RPC 2.0 stdio calls
- [x] **Live Smoke Test of UI & All 13 Free Plugins:**
  - [x] `streamlit run app.py` verified live at `http://localhost:8501` (`Extract`, `History`, `All Plugins`, Maps switch, real `books.toscrape.com` run with metrics, previews, downloads)
  - [x] `web_zero_key`, `web_feeds`, `documents`, `github_api` (fixed 301 redirect handling), `itunes_apps`, `package_registry`, `site_tech_inspector`, `arxiv_papers`, `openalex_works`, `hacker_news`, `wikidata`, `job_boards`, and `maps_places` (OpenStreetMap) all verified live with real data and exports
- [x] **Publish Prep:** Replaced `<OWNER>/<REPO>` with `ImaduddeenKhan/Omni-Extract` in `README.md`, `CITATION.cff`, `SUPPORT.md`, `.github/ISSUE_TEMPLATE/config.yml`, and `core/config.py`
  - [x] Initial release pushed to `https://github.com/ImaduddeenKhan/Omni-Extract` (`main`)
  - [ ] Post-push on GitHub: enable **GitHub Discussions** and add repo topics (`web-scraper`, `data-extraction`, `openstreetmap`, `openalex`, `arxiv`, `streamlit`, `ai-agents`, `mcp`, `open-source`)

---

## Final Step (After Everything Above Is Complete)
- [x] **High-Resolution Annotated Screenshots & Visual Workflow:**
  - [x] Captured live from `http://localhost:8501` + real CLI & Excel outputs
  - [x] `assets/workflow.png` (4-step end-to-end visual user workflow)
  - [x] `assets/screenshots/01-dashboard-annotated.png`
  - [x] `assets/screenshots/02-results-annotated.png`
  - [x] `assets/screenshots/03-maps-places-form.png`
  - [x] `assets/screenshots/04-maps-results-annotated.png`
  - [x] `assets/screenshots/05-history-annotated.png`
  - [x] `assets/screenshots/06-plugin-catalog-annotated.png`
  - [x] `assets/screenshots/07-cli-excel-demo.png`
  - [x] Embedded workflow & annotated screenshots directly into `README.md`
- [ ] **Optional Narrated Walkthrough Video / GIF:**
  - [ ] Record `assets/demo.mp4` and convert to `assets/demo.gif` following [`assets/RECORDING_GUIDE.md`](assets/RECORDING_GUIDE.md)
