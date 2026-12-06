# Alpha Work Log

## 2026-12-06 — Initial standalone public repository

- Extracted Alpha into standalone repository `pengyaoc/alpha` (`https://github.com/pengyaoc/alpha`).
- Vendored minimal HTTP/asset utilities (`alpha/web.py`), content-addressed media store (`alpha/media.py`), base CSS tokens (`alpha/static/css/base.css`), and Figtree webfont files directly into `alpha/static/` with zero external platform coupling or symlinks.
- Generalized privacy validator patterns (`alpha/format.py`), standalone `deploy/` templates (`/opt/alpha` defaults), CI workflow (`.github/workflows/ci.yml`), `skills/alpha-research/` playbooks, and tests (`tests/test_*.py`, `tests/test_web.py`, `tests/e2e/alpha.mjs`).
- Verification: `ruff check .` passed (`All checks passed!`), `pytest tests/ -v` passed (`31 passed`, including `test_vm_python_311_syntax_compatibility` and `tests/test_web.py`), and Playwright `tests/e2e/alpha.mjs` (`1440×900` desktop + `390×844` mobile across all 7 locally loaded companies, Dec 6 & Nov 18 permalinks, `/feed.xml`, `/health` == 7) passed with 0 errors and inspected screenshots (`alpha_desktop_home.png`, `alpha_desktop_overview.png`).
