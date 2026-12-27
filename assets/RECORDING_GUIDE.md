# OmniExtract — Demo Video & Screenshot Recording Guide

Use this storyboard once all items in [`LAUNCH_CHECKLIST.md`](../LAUNCH_CHECKLIST.md) are finalized.
For privacy, record **only the app/browser window (`http://localhost:8501`) and terminal window**, not your full desktop.

---

## Shot List (Screenshots for `README.md`)
Save high-resolution PNGs (1280×720 or 1920×1080) under `assets/screenshots/`:

1. `01-dashboard.png` — Main Streamlit UI showing the niche sidebar and `web_zero_key` form.
2. `02-maps-places.png` — OpenStreetMap `maps_places` results table (e.g., cafes in your chosen city).
3. `03-excel-export.png` — Opened `Master_Extraction_Database.xlsx` showing styled navy headers and tabs.
4. `04-cli-list.png` — Terminal output of `omniextract list` and `omniextract doctor`.
5. `05-plugin-catalog.png` — The **All Plugins** tab showing all 14 modules (13 free no-key).

---

## 90-Second Full Walkthrough Video Script (`assets/demo.mp4`)

| Timestamp | Visual | What to Highlight / Explain |
| :--- | :--- | :--- |
| `0:00 – 0:10` | Terminal: `pip install -e ".[docs]"` → `omniextract list` | Fast setup, 14 built-in plugins, 13 need zero API keys. |
| `0:10 – 0:25` | Launch `streamlit run app.py` → open `localhost:8501` | Unified local dashboard, clean niche categories in the sidebar. |
| `0:25 – 0:42` | Run `web_zero_key` on a public demo site (e.g., `books.toscrape.com`) | Tables, metadata, contacts, links extracted with **no LLM key**; preview tabs + download buttons. |
| `0:42 – 0:58` | Run `maps_places` (OpenStreetMap free) | Local businesses extracted with address, phone, website, coordinates, OSM link. |
| `0:58 – 1:12` | Quick switch: `github_api` or `arxiv_papers` or `job_boards` | Official free APIs — fast, reliable, structured output. |
| `1:12 – 1:24` | Open **History** tab + open exported `.xlsx` / `.csv` / `.db` | Timestamped runs (nothing overwritten), executive-styled Excel sheets. |
| `1:24 – 1:30` | Briefly show `AGENTS.md` / `llms-full.txt` | AI coding agents (Claude Code, Cursor, Antigravity, Copilot) can set it up and build new plugins automatically. |

---

## Recommended Capture Options on Windows
- **OBS Studio** (best for full narrated MP4 with window capture)
- **Windows Xbox Game Bar** (`Win + G`) or **Snipping Tool** (built-in video + screenshot capture)
- **ShareX** (great for crisp PNG screenshots & lightweight GIFs)
- **Optional GIF conversion** (if `ffmpeg` is installed):
  ```powershell
  ffmpeg -i assets\demo.mp4 -t 18 -vf "fps=10,scale=1000:-1:flags=lanczos" assets\demo.gif
  ```
