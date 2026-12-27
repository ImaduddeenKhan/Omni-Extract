# Security & Responsible Use Policy

## Reporting a Vulnerability
If you discover a security issue (e.g., XML parsing issue, path traversal in file upload, or accidental secret logging), please open a private security advisory on GitHub instead of posting details publicly.

## Security & Responsible Defaults
- **No secret persistence:** Manual API keys entered in the Streamlit UI or CLI are stored only in memory on the active `Config` object and are never written to disk or `.env`.
- **Safe XML parsing:** Uses `defusedxml` when installed for RSS/Atom, sitemaps, and arXiv feeds.
- **No bypass tooling:** OmniExtract intentionally does **not** include CAPTCHA solving, anti-bot evasion, or credential-bypass mechanisms. Use official APIs, local exports, or human-in-the-loop browser sign-in (`Headless = Off`).
- **Polite crawling:** `robots.txt` checks, per-domain rate limiting, and local caching are enabled by default. Users are responsible for complying with the terms of service and applicable laws of any source they extract from.
