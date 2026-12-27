## Summary
<!-- Briefly describe what this PR adds or fixes. -->

## Type of Change
- [ ] New extractor plugin (`extractors/`)
- [ ] Bug fix
- [ ] Core improvement (`core/`)
- [ ] UI / CLI improvement (`app.py` / `cli.py`)
- [ ] Documentation / AI-agent context (`README.md`, `AGENTS.md`, `llms*.txt`)
- [ ] Tests / CI / Tooling

## Checklist
- [ ] Follows `AGENTS.md` and plugin architecture conventions
- [ ] Offline unit tests added/updated in `tests/` (no live API calls in tests)
- [ ] `ruff check core extractors app.py cli.py tests` passes
- [ ] `pytest -v` (or `python -m unittest discover -s tests -v`) passes
- [ ] Updated `README.md` / `llms-full.txt` if plugins, params, or CLI flags changed
- [ ] No API keys/secrets committed, and no CAPTCHA-breaking or anti-bot bypass code
