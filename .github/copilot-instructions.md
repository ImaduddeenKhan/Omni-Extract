# GitHub Copilot Instructions — OmniExtract

Please read and follow [AGENTS.md](../AGENTS.md) for full architecture details, exact setup/test/lint commands, plugin conventions, gotchas, and responsible-use rules.

Quick rules:
- Use `unittest.TestCase` for offline tests so both `pytest` and `python -m unittest` pass.
- Close SQLite connections with `contextlib.closing(...)`.
- Surface errors via `ExtractionBundle.errors` / `LLMExtractionError`.
- Keep changes minimal and strictly aligned with the plugin architecture.
