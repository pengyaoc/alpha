# Agent Instructions — Alpha

Standalone public repository for the **Alpha** equity research web app (`https://github.com/pengyaoc/alpha`).

## Required Documentation

Keep these files updated alongside code, schema, or workflow changes:

- [docs/PRD.md](docs/PRD.md): user-facing product behavior, tabs, feeds, and legal disclaimers.
- [docs/ERD.md](docs/ERD.md): architecture, SQLite schema, Markdown/frontmatter parser, renderer, and deploy scripts.
- [WORK_LOG.md](WORK_LOG.md): concise dated record of changes, verification runs, and deployment state.

## Hard Constraints

- **Public repo hygiene:** Never commit personal data, vault folders (`*_vault`), private emails, local paths (`/Users/...`), SQLite databases (`data/`), or real VM hosts (`deploy/deploy.local.env`).
- **Python 3.11 compatibility:** All `.py` files under `alpha/` must parse cleanly under Python 3.11 (`tests/test_push_company.py::test_vm_python_311_syntax_compatibility`).
- **Zero dependency bloat:** Stick to Flask, Pillow, Gunicorn, and Python stdlib.

## Verification

```bash
.venv/bin/ruff check .
.venv/bin/pytest tests/ -v
```
