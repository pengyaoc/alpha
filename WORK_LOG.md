# Alpha Work Log

## 2026-12-06 — Deployed live to production VM (`wordpress-2-vm`)

- Provisioned `/opt/alpha` (`main`), system user `alpha`, `/etc/systemd/system/alpha.service` (`gunicorn` on `127.0.0.1:5004`), and `/etc/apache2/service-locations/alpha.conf` (public `AuthType None`, `Require all granted`, `RequestHeader unset X-Remote-Email`).
- Deployed all 7 companies via `python -m alpha.scripts.push_company --deploy`: `nvda` (`BUY $260`, Dec 6 refresh, 4 updates, 20 sections, 33 charts), `googl` (`HOLD $280`, 22 sections, 0 charts), `meta` (`BUY $750`, 22 sections, 33 charts), `msft` (`HOLD $505`, 22 sections, 34 charts), `spcx` (`SELL $75`, 23 sections, 34 charts), `tsla` (`SELL $85`, 19 sections, 33 charts), and `uber` (`BUY $100`, 22 sections, 35 charts) — 202 charts total.
- Live verification: `https://pengyaochen.com/alpha/` and Apache static assets return `HTTP 200` with zero cookies, `/health` returns `{"companies":7,"status":"ok"}`, `BASE_URL=https://pengyaochen.com/alpha node tests/e2e/alpha.mjs` passed across all 7 tickers desktop (`1440×900`) and mobile (`390×844`) with zero `AH01102` proxy resets, cohosted apps untouched (`plainly=200`, `distill=401`), and `ruff check .` / `pytest tests/ -v` (`32 passed`) green.

## 2026-12-06 — Fix Apache mod_proxy keep-alive reset on concurrent dossier bursts

- Fixed `deploy/alpha.conf` (`ProxyPass /alpha/ http://127.0.0.1:5004/ disablereuse=On retry=0`) and raised `backlog = 128` in `deploy/gunicorn_config.py` after live Playwright burst testing caught `AH01102 (104) Connection reset by peer` when Apache reused expired Gunicorn keep-alive sockets across 33–35 chart HTTP/2 dossier loads. Updated `docs/ERD.md`.

## 2026-12-06 — Fix remote push script & system systemd unit ahead of VM deploy

- Fixed `alpha/scripts/push_remote.py` to default to `<repo_root>/.venv/bin/python` (with `ALPHA_VM_PYTHON` override) and check `remote_db` existence via `sudo -u <svc> test -f` (required when `data/` is mode `700`). Added regression coverage in `tests/test_push_company.py`.
- Updated `deploy/alpha.service` to a system unit (`/etc/systemd/system/alpha.service` running under system user `alpha`), and updated `deploy/RUNBOOK.md`, `deploy/deploy.local.env.example`, and `docs/ERD.md`.

## 2026-12-06 — Initial standalone public repository

- Extracted Alpha into standalone repository `pengyaoc/alpha` (`https://github.com/pengyaoc/alpha`).
- Vendored minimal HTTP/asset utilities (`alpha/web.py`), content-addressed media store (`alpha/media.py`), base CSS tokens (`alpha/static/css/base.css`), and Figtree webfont files directly into `alpha/static/` with zero external platform coupling or symlinks.
- Generalized privacy validator patterns (`alpha/format.py`), standalone `deploy/` templates (`/opt/alpha` defaults), CI workflow (`.github/workflows/ci.yml`), `skills/alpha-research/` playbooks, and tests (`tests/test_*.py`, `tests/test_web.py`, `tests/e2e/alpha.mjs`).
- Verification: `ruff check .` passed (`All checks passed!`), `pytest tests/ -v` passed (`31 passed`, including `test_vm_python_311_syntax_compatibility` and `tests/test_web.py`), and Playwright `tests/e2e/alpha.mjs` (`1440×900` desktop + `390×844` mobile across all 7 locally loaded companies, Dec 6 & Nov 18 permalinks, `/feed.xml`, `/health` == 7) passed with 0 errors and inspected screenshots (`alpha_desktop_home.png`, `alpha_desktop_overview.png`).
