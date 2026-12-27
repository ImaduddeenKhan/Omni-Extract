<div align="center">

<img src="assets/banner.svg" alt="OmniExtract Banner" width="100%" />

<br />

[![Python 3.10+](https://img.shields.io/badge/python-3.10+-3776AB?logo=python&logoColor=white)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/license-MIT-22C55E.svg)](LICENSE)
[![Zero-Key Plugins](https://img.shields.io/badge/free%20no--key%20plugins-13%2F14-10B981.svg)](#-built-in-extractor-plugins)
[![AI-Agent Ready](https://img.shields.io/badge/AI%20Agents-AGENTS.md%20%7C%20llms.txt-0EA5E9.svg)](#-use-with-your-ai-agent)
[![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](CONTRIBUTING.md)

[![CI](https://github.com/ImaduddeenKhan/Omni-Extract/actions/workflows/ci.yml/badge.svg)](https://github.com/ImaduddeenKhan/Omni-Extract/actions/workflows/ci.yml)
[![GitHub Stars](https://img.shields.io/github/stars/ImaduddeenKhan/Omni-Extract?style=social)](https://github.com/ImaduddeenKhan/Omni-Extract/stargazers)
[![GitHub Forks](https://img.shields.io/github/forks/ImaduddeenKhan/Omni-Extract?style=social)](https://github.com/ImaduddeenKhan/Omni-Extract/network/members)
[![GitHub Issues](https://img.shields.io/github/issues/ImaduddeenKhan/Omni-Extract)](https://github.com/ImaduddeenKhan/Omni-Extract/issues)

<p>
  <strong><a href="#-how-it-works-visual-workflow">Workflow</a></strong> ·
  <strong><a href="#-annotated-screenshots">Screenshots</a></strong> ·
  <strong><a href="#-quickstart-zero-api-keys">Quickstart</a></strong> ·
  <strong><a href="#-built-in-extractor-plugins">Plugins</a></strong> ·
  <strong><a href="#-use-with-your-ai-agent">AI Agents</a></strong> ·
  <strong><a href="#-interactive-examples">Examples</a></strong> ·
  <strong><a href="CONTRIBUTING.md">Contributing</a></strong>
</p>

<sub><em>Formerly named <strong>Best Website Extractor Ever</strong>.</em></sub>

</div>

---

## 🧭 How It Works (Visual Workflow)

<p align="center">
  <img src="assets/workflow.png" alt="OmniExtract 4-Step User Workflow" width="100%" />
</p>

1. **Pick a Niche & Source** — Choose any of the **14 plugins across 6 niches** (13 require zero API keys) and paste a URL, city, document, or query.
2. **Run & Preview Live** — Execute locally with polite rate limits and SQLite caching; inspect structured rows right inside your browser.
3. **Extract Free APIs & Maps** — Query OpenStreetMap places, GitHub repos, arXiv papers, OpenAlex works, Hacker News, Wikidata, and public job boards.
4. **Track, Export & Automate** — Audit every job in local SQLite **History**, download styled Excel/CSV/JSONL/SQLite/MD, or invoke all 14 tools via CLI or MCP.

---

## 📸 Annotated Screenshots

Every screenshot below was captured **live from `http://localhost:8501`** (plus real CLI & Excel output) and annotated with numbered callouts and definitions:

<details open>
<summary><strong>Step 1 — Zero-Key Web Dashboard (Localhost Setup)</strong></summary>

*Launch with `omniextract ui`. Forms auto-render for every plugin across 6 niches — paste a URL, keep local SQLite caching enabled, and run in 1 click.*

![Step 1 — Zero-Key Web Dashboard](assets/screenshots/01-dashboard-annotated.png)

</details>

<details open>
<summary><strong>Step 2 — Live Extraction Results, Metrics & Downloads</strong></summary>

*Real extraction on `books.toscrape.com` completing in `0.14s` with 79 structured records across 3 preview tabs and 1-click file downloads.*

![Step 2 — Extraction Results & Downloads](assets/screenshots/02-results-annotated.png)

</details>

<details>
<summary><strong>Maps Mode — Free OpenStreetMap Local Places Finder (No API Key)</strong></summary>

*Wide dashboard layout showing the niche sidebar, export format checkboxes, built-in place categories, custom OSM tag override, and `openstreetmap` default provider.*

![Maps & Local Places Form](assets/screenshots/03-maps-places-form.png)

</details>

<details>
<summary><strong>Live Maps Output — Austin, TX Cafes Extracted in 2.08s</strong></summary>

*10 real cafes pulled via Nominatim + Overpass API with address, phone, website, opening hours, and coordinates — saved in a timestamped folder.*

![Maps & Local Places Live Output](assets/screenshots/04-maps-results-annotated.png)

</details>

<details>
<summary><strong>Audit & History — Local SQLite Run Tracker</strong></summary>

*Private local history table logging timestamp, plugin, source, record count, and status across every UI and CLI extraction.*

![SQLite Extraction History Tab](assets/screenshots/05-history-annotated.png)

</details>

<details>
<summary><strong>Plugin Catalog — 14 Auto-Registered Extractors (13 Zero-Key)</strong></summary>

*Dynamically populated from `core/base.py`'s registry — drop in a new `BaseExtractor` class and it automatically appears in the UI, CLI, and MCP server.*

![All 14 Built-in Plugins Catalog](assets/screenshots/06-plugin-catalog-annotated.png)

</details>

<details>
<summary><strong>CLI Automation + Styled Multi-Tab Excel Export</strong></summary>

*Real `omniextract list` output alongside a preview rendered directly from the generated `Master_Extraction_Database.xlsx` workbook (navy `#1E3A8A` headers, zebra stripes, auto-filters, and separate tabs).*

![CLI and Real Excel Output Demo](assets/screenshots/07-cli-excel-demo.png)

</details>

---

## ✨ Why OmniExtract?

Most scrapers either break when a layout changes, demand paid API keys just to start, or dump raw HTML nobody can read. **OmniExtract** puts everything in one clean, modular, free-API-first repo:

| Capability | What You Get |
| :--- | :--- |
| 🆓 **Zero-Key Quick Start** | **13 of 14** plugins work immediately with **no API key** and **no paid subscription**. |
| 🧩 **1-Contract Plugin System** | Every niche subclasses `BaseExtractor` and auto-appears in the Web UI and CLI. |
| 🖥️ **Unified Local UI + CLI** | Run interactively in Streamlit (`omniextract ui`) or script via Typer CLI (`omniextract run`). |
| 📊 **6 Export Formats** | Styled multi-tab **Excel (.xlsx)**, individual `.xlsx`, **CSV**, **JSON**, **JSONL**, **SQLite (.db)**, and **Markdown KB** in timestamped run folders. |
| 🤖 **AI-Agent Ready** | Ships with [`AGENTS.md`](AGENTS.md), [`CLAUDE.md`](CLAUDE.md), [`.cursor/rules`](.cursor/rules/omniextract.mdc), [`copilot-instructions.md`](.github/copilot-instructions.md), [`llms.txt`](llms.txt), [`llms-full.txt`](llms-full.txt), and an installable [`SKILL.md`](skills/omniextract/SKILL.md). |
| 🧠 **Optional Bring-Your-Own AI** | Gemini, OpenAI, Anthropic, Groq, DeepSeek, OpenRouter, or **100% free local Ollama**, with token-aware chunking & batched extraction. |
| 🛡️ **Responsible & Polite** | Honors `robots.txt` by default, rate-limits per domain, caches locally, prefers official APIs, and supports visible-browser mode (`Headless = Off`) for manual sign-in. **No** CAPTCHA-breaking or anti-bot bypass features. |

---

## 🤖 Use With Your AI Agent

Working with **Claude Code, Cursor, Antigravity, GitHub Copilot, Codex, Windsurf, or Aider**? This repo is built so your agent can set up, run, and extend OmniExtract in one shot:

```text
Read AGENTS.md and llms-full.txt in this repository.
Install OmniExtract with `pip install -e ".[docs]"`, run `omniextract doctor`,
and verify tests pass with `python -m unittest discover -s tests -v`.
Then help me run <describe what you want to extract> and export to Excel and CSV.
```

<details>
<summary><strong>📂 See all agent-ready files included in this repo</strong></summary>

| File | Designed For | Purpose |
| :--- | :--- | :--- |
| [`AGENTS.md`](AGENTS.md) | All coding agents | Single source of truth: exact setup/lint/test commands, architecture map, Windows/SQLite gotchas, safety rules. |
| [`CLAUDE.md`](CLAUDE.md) | Claude Code | Quick pointer to `AGENTS.md` + verification commands. |
| [`.cursor/rules/omniextract.mdc`](.cursor/rules/omniextract.mdc) | Cursor | Always-on workspace rule pointing to `AGENTS.md`. |
| [`.github/copilot-instructions.md`](.github/copilot-instructions.md) | GitHub Copilot | Repo-level instructions for Copilot Chat & Workspace. |
| [`llms.txt`](llms.txt) | Web-fetching LLMs & agents | Curated structured index of docs and core source files. |
| [`llms-full.txt`](llms-full.txt) | One-shot agent context | Complete reference: all 14 plugins, params, exports, SDK & plugin templates. |
| [`skills/omniextract/SKILL.md`](skills/omniextract/SKILL.md) | Agent Skills runtimes | Portable skill manifest to install and invoke OmniExtract automatically. |
| [`mcp_server.py`](mcp_server.py) | MCP Clients (Claude, Cursor, Antigravity, VS Code) | Zero-dependency stdio MCP server exposing all 14 plugins as native tools (`omniextract mcp`). |

</details>

<details>
<summary><strong>🔌 Connect as an MCP Server (Zero Extra Installs)</strong></summary>

Add this to your MCP client config (Claude Desktop, Cursor, Antigravity, VS Code):

```json
{
  "mcpServers": {
    "omniextract": {
      "command": "omniextract",
      "args": ["mcp"]
    }
  }
}
```

Exposes `list_extractors` plus `extract_<plugin_id>` for all 14 plugins with optional inline preview and file export (`master_excel,csv,json,jsonl,sqlite,markdown`).

</details>

---

## 🏗️ Architecture

```mermaid
flowchart LR
    UI["Streamlit UI\n(app.py)"] --> REG["Plugin Registry\n(core/base.py)"]
    CLI["Typer CLI\n(cli.py)"] --> REG
    AG["AI Agents\n(AGENTS.md / SKILL.md)"] --> CLI

    REG --> W["Web & Content\n(Zero-Key · Feeds · AI)"]
    REG --> M["Maps & Places\n(OSM · Geoapify · Google)"]
    REG --> D["Documents & OCR\n(PDF · DOCX · CSV · OCR)"]
    REG --> A["Apps & Dev\n(GitHub · iTunes · PyPI/npm)"]
    REG --> R["Research & News\n(arXiv · OpenAlex · HN · Wikidata)"]
    REG --> J["Jobs & Careers\n(Greenhouse · Lever · Ashby)"]

    W & M & D & A & R & J --> BUNDLE["ExtractionBundle"]
    BUNDLE --> CACHE["SQLite Cache & History"]
    BUNDLE --> EXP["MultiFormatExporter\nXLSX · CSV · JSON · JSONL · DB · MD"]
```

---

## 🚀 Quickstart (Zero API Keys)

```bash
# 1. Install core + document extractors (editable)
pip install -e ".[docs]"

# 2. Check environment & available plugins
omniextract doctor
omniextract list

# 3. Launch the unified local dashboard
streamlit run app.py   # or: omniextract ui
```

Open **`http://localhost:8501`**, pick a niche in the sidebar, and click **Run Extraction**.

<details>
<summary><strong>🐳 Run with Docker (One Command)</strong></summary>

```bash
docker compose up --build
```

Then open `http://localhost:8501`. All exported datasets persist inside `./output/`.

</details>

<details>
<summary><strong>📦 Optional Extras (Install Only What You Need)</strong></summary>

```bash
pip install -e ".[browser]"   # Crawl4AI + Playwright for JS-heavy sites (then: playwright install chromium)
pip install -e ".[ai]"        # LiteLLM + tiktoken for AI structured extraction (BYOK or local Ollama)
pip install -e ".[ocr]"       # Pillow + pytesseract for local image OCR
pip install -e ".[all]"       # Everything
pip install -e ".[dev]"       # pytest, pytest-asyncio, ruff
```

</details>

<details>
<summary><strong>🔑 Optional <code>.env</code> Configuration</strong></summary>

Copy `.env.example` to `.env` **only** if you want to add:
- An LLM key (`GEMINI_API_KEY`, `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GROQ_API_KEY`, `DEEPSEEK_API_KEY`, `OPENROUTER_API_KEY`) — or use local `ollama/llama3.2` for **\$0**.
- `GITHUB_TOKEN` (optional — raises GitHub API rate limit from 60 to 5,000 req/hr).
- `GOOGLE_PLACES_API_KEY` or `GEOAPIFY_API_KEY` (optional — OpenStreetMap works with **no key**).
- `CONTACT_EMAIL` (optional — polite pool for OpenAlex / Nominatim).

</details>

---

## 🧩 Built-in Extractor Plugins

| Category | Plugin ID | What It Extracts | API Key? |
| :--- | :--- | :--- | :---: |
| **Web & Content** | `web_zero_key` | HTML tables, JSON-LD / Schema.org, OpenGraph/meta, emails, phones, socials, links | 🟢 Free |
| **Web & Content** | `web_feeds` | RSS, Atom, `sitemap.xml`, and `sitemapindex` | 🟢 Free |
| **Web & Content** | `web_ai` | AI entities, FAQs, pricing, categories, contacts, reviews, or custom prompt | 🟡 BYOK / Ollama |
| **Maps & Local Places** | `maps_places` | Local businesses via OpenStreetMap (Nominatim + Overpass) + optional Geoapify / Google Places | 🟢 Free (OSM) |
| **Documents & OCR** | `documents` | PDF, DOCX, CSV/TSV, XLSX/XLS, JSON/JSONL, TXT/MD, images (local OCR) | 🟢 Free & Local |
| **Apps & Developer** | `github_api` | Repos, search results, open issues, and releases | 🟢 Free* |
| **Apps & Developer** | `itunes_apps` | iOS / macOS app metadata via Apple iTunes Search API | 🟢 Free |
| **Apps & Developer** | `package_registry` | PyPI & npm package metadata, versions, licenses, deps | 🟢 Free |
| **Apps & Developer** | `site_tech_inspector` | HTTP & security headers, `robots.txt` status, CMS/framework signatures | 🟢 Free |
| **Research & Public Data** | `arxiv_papers` | arXiv preprints, authors, categories, DOIs, abstracts, PDF links | 🟢 Free |
| **Research & Public Data** | `openalex_works` | Scholarly works, citation counts, venues, DOIs, open-access URLs | 🟢 Free |
| **Research & Public Data** | `hacker_news` | Stories, points, comments, authors, URLs (Algolia HN API) | 🟢 Free |
| **Research & Public Data** | `wikidata` | Structured knowledge-graph entities, Q-IDs, aliases, URLs | 🟢 Free |
| **Jobs & Careers** | `job_boards` | Open roles from public **Greenhouse**, **Lever**, and **Ashby** JSON feeds | 🟢 Free |

<sub>*Optional `GITHUB_TOKEN` increases rate limits.</sub>

---

## 💻 Interactive Examples

<details open>
<summary><strong>CLI Recipes</strong></summary>

```bash
# Tables, JSON-LD, contacts & links (zero API keys)
omniextract run web_zero_key -p url=https://books.toscrape.com -f master_excel,csv,json

# Cafes in Austin via free OpenStreetMap
omniextract run maps_places -p location="Austin, TX" -p category=cafe -p limit=30 -f master_excel,csv

# arXiv papers into JSONL + Markdown knowledge base
omniextract run arxiv_papers -p query="retrieval augmented generation" -p limit=20 -f jsonl,markdown

# Inspect a GitHub repository (metadata, open issues, releases)
omniextract run github_api -p mode=inspect_repo -p query=tiangolo/fastapi -f master_excel

# Public job postings filtered by keyword into CSV + SQLite
omniextract run job_boards -p provider=greenhouse -p company_slug=stripe -p keyword_filter=python -f csv,sqlite
```

</details>

<details>
<summary><strong>Python SDK</strong></summary>

```python
import extractors  # registers all 14 built-in plugins
from core import Config, MultiFormatExporter, registry

cfg = Config.load()
plugin = registry.get("maps_places")
bundle = plugin.run({"location": "Bengaluru, India", "category": "cafe", "limit": 20}, cfg)

exporter = MultiFormatExporter(cfg.output_dir)
run_dir, files = exporter.export_all_requested(
    bundle.datasets,
    export_formats=["master_excel", "csv", "json", "sqlite"],
    source=bundle.source,
    run_prefix="cafes_blr",
)
print(bundle.summary())
print("Exported:", files)
```

</details>

<details>
<summary><strong>Write Your Own Plugin in ~20 Lines</strong></summary>

```python
from core.base import BaseExtractor, ProgressCallback
from core.config import Config
from core.models import ExtractionBundle, ExtractorCategory, ExtractorMeta, FieldSpec

class MyExtractor(BaseExtractor):
    meta = ExtractorMeta(
        id="my_extractor",
        name="My Extractor",
        category=ExtractorCategory.RESEARCH,
        description="Extracts structured records from a free public API.",
        icon="✨",
        requires_api_key=False,
        fields=[FieldSpec(name="query", label="Query", required=True)],
    )

    def run(self, params, config: Config, progress_callback: ProgressCallback = None) -> ExtractionBundle:
        return ExtractionBundle(
            extractor_id=self.meta.id,
            source=str(params.get("query", "")),
            datasets={"items": [{"name": "example"}]},
        )
```

Register it in `extractors/__init__.py` and it automatically appears in both the **Streamlit UI** and **`omniextract list`**. See [CONTRIBUTING.md](CONTRIBUTING.md) for the full checklist.

</details>

---

## 🗺️ Roadmap

- [x] Core stabilization, Crawl4AI reuse, token-aware chunking, SQLite cache & history
- [x] Plugin architecture + 14 built-in plugins (13/14 zero API keys)
- [x] Multi-format exporter (`xlsx`, `csv`, `json`, `jsonl`, `sqlite`, `md`)
- [x] Unified Streamlit UI, Typer CLI, Docker, CI & Release workflows
- [x] AI-agent context kit (`AGENTS.md`, `CLAUDE.md`, Cursor rule, Copilot instructions, `llms*.txt`, `SKILL.md`)
- [x] Zero-dependency **MCP server** wrapping `registry` (`mcp_server.py`, `omniextract mcp`) so Claude/Cursor/Antigravity can call all 14 tools directly
- [ ] Scheduled/recurring extractions with diff alerts (new jobs, changed prices, new releases)
- [ ] More free public connectors (PubMed, CrossRef, openFDA, SEC EDGAR, World Bank, Reddit/YouTube official APIs)
- [x] High-resolution annotated screenshots & 4-step visual workflow (`assets/workflow.png`, `assets/screenshots/`)
- [ ] Optional narrated demo video / looping GIF (see [`assets/RECORDING_GUIDE.md`](assets/RECORDING_GUIDE.md))

---

## 🤝 Community, Citation & Contributing

- **Contribute:** Read [CONTRIBUTING.md](CONTRIBUTING.md) · Open a [New Extractor Proposal](.github/ISSUE_TEMPLATE/new_extractor.yml) or [Bug Report](.github/ISSUE_TEMPLATE/bug_report.yml).
- **Support:** See [SUPPORT.md](SUPPORT.md) · **Code of Conduct:** [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) · **Security:** [SECURITY.md](SECURITY.md).
- **Changelog:** [CHANGELOG.md](CHANGELOG.md) · **Cite:** Click GitHub's *Cite this repository* button (powered by [CITATION.cff](CITATION.cff)).

<div align="center">

**If OmniExtract saves you time, please consider giving it a ⭐ Star on GitHub — it helps others discover the project!**

<sub>Licensed under the <a href="LICENSE">MIT License</a>.</sub>

</div>
