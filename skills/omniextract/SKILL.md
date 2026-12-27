---
name: omniextract
description: Set up and run OmniExtract to pull structured data from websites, OpenStreetMap places, local documents (PDF/DOCX/CSV/XLSX/OCR), GitHub, iOS App Store, PyPI/npm, arXiv, OpenAlex, Hacker News, Wikidata, and public job boards (Greenhouse/Lever/Ashby) into Excel, CSV, JSON, JSONL, SQLite, or Markdown.
---

# OmniExtract Agent Skill

Use this skill when the user wants to install, configure, or run OmniExtract locally.

## 1. Setup Check
1. Check if `omniextract` is installed: `omniextract doctor`.
2. If missing, install core + document support from the repo root:
   ```bash
   pip install -e ".[docs]"
   ```
3. Only install optional extras if the user explicitly asks:
   - JS-heavy sites: `pip install -e ".[browser]" && playwright install chromium`
   - AI/LLM extraction: `pip install -e ".[ai]"` (supports free local `ollama/llama3.2` or BYOK)
   - Image OCR: `pip install -e ".[ocr]"`

## 2. Running Extractions
Prefer **zero-key** plugins first (`13/14` need no API key):
- Website tables, JSON-LD, meta, contacts, links: `omniextract run web_zero_key -p url=<URL> -f master_excel,csv,json`
- RSS / Atom / Sitemap: `omniextract run web_feeds -p url=<FEED_URL>`
- Local places (OpenStreetMap free): `omniextract run maps_places -p location="<CITY>" -p category=<CAT> -p limit=30`
- Local files: `omniextract run documents -p file_path=<PATH>`
- GitHub: `omniextract run github_api -p mode=inspect_repo -p query=<owner/repo>`
- Apps (iOS): `omniextract run itunes_apps -p term="<KEYWORD>"`
- Packages: `omniextract run package_registry -p registry=pypi -p packages=<pkg1,pkg2>`
- Papers: `omniextract run arxiv_papers -p query="<QUERY>"` or `openalex_works`
- Jobs: `omniextract run job_boards -p provider=greenhouse -p company_slug=<SLUG>`

Launch the local UI anytime with: `omniextract ui` (or `streamlit run app.py`).

## 3. Rules
- Never attempt to bypass CAPTCHAs or anti-bot challenges. If a page returns a challenge, tell the user or suggest `Headless = Off` for manual verification or an official API alternative.
- Report the exact output folder path and any errors/warnings from `ExtractionBundle.errors`.
