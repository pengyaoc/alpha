# Alpha Work Log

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
