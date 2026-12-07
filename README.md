# Alpha

Lightweight, self-hosted public equity research web application for living single-company dossiers, dated thesis updates, valuation signals, and progressive agent workflows.

- **Public & sign-in-free:** Zero user accounts, zero cookies, zero personal portfolio or private path leakage (enforced by validation before import).
- **Two-speed research structure:** Reverse-chronological **Updates** stream (`Earnings`, `News`, `Model Update`, `Valuation`) paired with an in-place **Evergreen Dossier**, **Current Model**, **P0 Signals & Falsifiers**, **Model Assumptions**, **Active Conflicts**, and **Open Questions**.
- **Tiny runtime footprint:** Pure Python 3.11+, Flask, Pillow, Gunicorn, and SQLite + content-addressed chart storage. No JS bundler, no Node runtime in production.

## Quick Start

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/pip install -e .

# Run unit tests & lint
.venv/bin/ruff check .
.venv/bin/pytest tests/ -v

# Import a validated company folder locally and start dev server (:5004)
.venv/bin/python -m alpha.scripts.push_company /path/to/<ticker> --dry-run
.venv/bin/python -m alpha.scripts.push_company /path/to/<ticker>
PORT=5004 .venv/bin/python -m alpha.app
```

Open [http://127.0.0.1:5004](http://127.0.0.1:5004).

## Repository Layout

- `alpha/`: Flask app (`app.py` factory + dev server, `app_prod.py` gunicorn entry, `routes.py`, `models.py`, `format.py`, `render.py`, `media.py`, `web.py`), Jinja templates, CSS/JS/fonts, and publishing scripts (`push_company.py`, `export_company.py`, `push_remote.py`, `media_transfer.py`).
- `skills/alpha-research/`: Agent workflow skill (`SKILL.md`, `references/`) for initiating new companies and publishing incremental updates backed by primary SEC filings and financial models.
- `deploy/`: Systemd unit, Apache reverse-proxy config, Gunicorn config, and deployment runbook (`deploy/RUNBOOK.md`).
- `docs/`: Product Requirements ([docs/PRD.md](docs/PRD.md)) and Engineering Reference ([docs/ERD.md](docs/ERD.md)).
- `tests/`: Unit test suite (`pytest`) and browser Playwright verification (`tests/e2e/alpha.mjs`).

## Disclaimer

All research content served by Alpha represents personal research prepared for informational and educational purposes only. It is not financial, investment, legal, or tax advice, and not a recommendation to buy, sell, or hold any security.
