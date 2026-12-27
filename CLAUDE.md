# CLAUDE.md

See [AGENTS.md](AGENTS.md) for the single source of truth on setup commands, architecture, plugin conventions, gotchas, and safety rules for this repository.

Quick verification after any edit:
```bash
ruff check core extractors app.py cli.py tests
python -m unittest discover -s tests -v
```
