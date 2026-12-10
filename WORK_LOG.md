# Alpha Work Log

## 2026-12-09 — NVIDIA Q3 FY2027 10-Q

- Published a fifth NVDA update and refreshed the Overview and seven dossier sections. The 10-Q confirms November earnings and details control remediation, the Taiwan export contingency, and maximum gross guarantees. The BUY rating and $260 target reflect the existing governance discount and operating forecasts. The $132.89 December 9 close implies +95.7% upside.
- Verified the Alpha import, prior updates, 20 dossier sections, and 33 chart references. Ruff passed and pytest passed all 39 tests. The live Overview, Updates, new permalink, dossier anchors, sample chart, Atom feed, and health endpoint passed. The content is current on the VM running main at `f2b388a` and in the local Alpha database.

## 2026-12-06 — Wrap long rail call-to-action buttons

- **Fix (`alpha/static/css/alpha.css`):** The longer dossier-count label ("Open full dossier (20 sections · 33 charts) →") overflowed the `nowrap` rail button on the update detail page and was clipped at both edges. `.rail-cta .card-action-btn` now wraps and centers its text. The problem was found in the live e2e screenshots.
- **Verification:** Ruff clean, `pytest` 38 passed. A local Playwright check at 1440px and 1100px found no overflow.
- **Deployed:** `a866c59` pulled to `/opt/alpha` and `alpha.service` restarted. The live CSS serves the new rule. `tests/e2e/alpha.mjs` against the live site gave `436 ok, 0 FAIL` on Chromium desktop 1440×900, Chromium mobile 390×844, and WebKit mobile 390×844, both before and after this fix, with no failed first-party requests or console errors. The desktop update-detail screenshot shows the wrapped button.

## 2026-12-06 — Structure, schema, and duplication cleanup

- **App structure:** Merged `alpha/app_base.py` into `alpha/app.py` (factory + dev server); `alpha.app_prod:app` is unchanged for gunicorn. Removed unused `IS_DEVELOPMENT` / `base_path` context and the `ALPHA_STATIC_DIR_OVERRIDE` hook (it hashed files from a different folder than Flask served). `asset_v` now caches hashes per file instead of re-reading every asset on every request.
- **Database (`alpha/models.py`):** One `INSERT … ON CONFLICT(ticker) DO UPDATE` upsert and a generic `_insert()` replace three hand-maintained 26-column lists. Dropped unused computed columns (`section_words`, `image_count`, `latest_update_*`, which were three correlated subqueries per company). The feed index now matches its `ORDER BY` (`idx_updates_published`); the mismatched `idx_updates_date` and the redundant `idx_sections_ord` are dropped on startup. `/updates` no longer loads update bodies.
- **Duplication:** `format.iter_blocks()` / `chart_name()` are shared by the validator, importer, renderer, and `push_company`. `load_company()` has one section loader for grouped and flat dossiers, and `validate_company()` has one loop for sections and updates. Table rendering computes column layout once. `export_company.py` reuses the model field lists and one frontmatter writer. `push_remote.py` reuses `_gcloud()` and `config.default_media_dir()`. Routes use one lowercase-ticker redirect hook in place of four copies. Repeated template fragments now live in `_macros.html`. Test fixtures moved to `tests/helpers.py`.
- **Fixes:** The Overview assumptions table rendered `secondary-estimate` / `verified-primary` as unstyled `status-secondary` / `status-verified` classes; it now uses the same `status_pill()` as Markdown tables. Nested `charts/a/b.png` paths used to pass validation but render nothing; they are now rejected. Removed a stray `</div>` in `updates.html`. "1 sections / 1 charts" is now pluralised correctly.
- **Verification:** `ruff check .` clean; `pytest tests/ -q` `38 passed` (new: lowercase redirects, status pills, nested chart paths, index migration). A render-equivalence check over 419 randomized tables and README blocks found 0 diffs against the previous renderer. All 36 pages were rendered from a copy of the 7-company DB with the old and the new code. The only differences are the intended ones: the stray `</div>`, the dossier-count wording, indentation, and the order of same-date, same-slug updates on `/updates` and the feed. That order was previously undefined and is now made deterministic with a `ticker` tie-breaker. Playwright e2e not run.
- **Deployed:** `cfa51b4` pulled to `/opt/alpha` and `alpha.service` restarted. Live `/health` reports 7 companies. `/`, `/watchlist`, `/updates`, `/feed.xml`, `/nvda`, `/nvda/updates`, and `/nvda/dossier` return 200 both locally and through the public proxy, and `/NVDA` returns 302. A versioned CSS file and a versioned chart return 200. The live DB now has only `idx_updates_published`; the superseded indexes were dropped on startup.

## 2026-12-06 — Signature alpha logo and site icons

- Replaced the header's font glyph with the selected custom cream α on a burgundy tile, retaining the serif Alpha wordmark and existing header dimensions.
- Added a shared SVG mark, ICO fallback, Apple touch icon, app icons, browser-mode web manifest, and theme color. Asset links use existing prefix-aware URLs and content-hash versioning. Updated PRD and ERD.
- Verification: Ruff clean; pytest `34 passed` (including Python 3.11 syntax compatibility); inspected local browser screenshots at 1440px desktop and 390px mobile. Verified all brand asset responses and immutable caching at `/` and `/alpha/`, manifest scope/start/icon resolution, PNG dimensions, opaque Apple background, and 16/32/48px ICO frames.
- Deployed `06e592d` from pushed `main` to `/opt/alpha` and restarted `alpha.service`. Live `/alpha/health` reports seven companies; `/alpha/nvda` returns 200. All six brand files return 200 with appropriate MIME types and byte-for-byte parity with the committed assets. Inspected live desktop/mobile headers; mobile has no horizontal overflow.

## 2026-12-06 — Move cross-watchlist feed from `/latest` to `/updates`

- **Route (`alpha/routes.py`):** `GET /latest` → `GET /updates` (endpoint `alpha.updates`, template `updates.html`, `data-page="updates"`). No redirect: `/latest` now returns 404 by design. Nav, footer, and Home "All updates →" links follow the new endpoint; `docs/PRD.md`, `docs/ERD.md`, `tests/test_routes.py` (asserts `/latest` 404), and `tests/e2e/alpha.mjs` updated.

## 2026-12-06 — Rename "Latest" nav to "Updates" and drop watched-stocks rail

- **Nav (`alpha/templates/base.html`):** Top nav and footer label "Latest" → "Updates" (URL stays `/latest` so existing links keep working). Page heading/title "Latest Coverage" → "Updates".
- **Updates page (`alpha/templates/latest.html`, `alpha/static/css/alpha.css`):** Removed the **Watched Stocks** rail; the feed is now one full-width column. Deleted unused `.latest-grid`, `.latest-rail`, and `.watch-list-compact` rules. Updated `docs/PRD.md`, `docs/ERD.md`, `tests/test_routes.py`, and `tests/e2e/alpha.mjs`.

## 2026-12-06 — Align mobile watchlist columns

- **Fix (`alpha/static/css/alpha.css`):** Mobile (`<= 640px`) `.watch-metrics` used `auto auto` columns, so rating pills and target/upside shifted per row with text width. Now fixed `3.8rem 3.5rem` columns with the rating pill pinned to column 1 and target/upside to column 2, so ticker, name, rating, and right-aligned numbers share edges on Home and `/watchlist`.
- **Verification:** Measured element edges at 390px — every row identical (ticker 12px, name 86px, rating 255px, target/upside right 378px), no overflow; `ruff`, `pytest`, and live Playwright e2e passed after deploy.

## 2026-12-06 — Split busy Watchlist home into concise Home + full Watchlist page

- **IA (`alpha/routes.py`, `alpha/templates/base.html`):** `/` is now a concise **Home** with two truncated panels — **Latest Updates** (`HOME_UPDATE_LIMIT = 6`) and **Watchlist** (`HOME_WATCHLIST_LIMIT = 5`, linking **All N stocks →**). New `GET /watchlist` lists every stock. Nav is now Home · Watchlist · Latest; breadcrumb and 404 links updated.
- **Removed repeated per-stock UI:** Dropped the per-card Overview / Updates (N) / Dossier button rows, thesis lines, and latest-update links from the watchlist, plus the mobile "Latest" banner and the per-stock Overview · Updates · Dossier links in the `/latest` rail. Each stock is now one compact single-link row (`_watch_row.html`) that opens its Overview, where the company tabs already live. Updates on Home use `_update_brief.html`.
- **Styles/JS (`alpha/static/css/alpha.css`, `alpha/static/js/alpha.js`):** Added `.home-grid`, `.brief-*`, `.watch-*` row styles (green/red signed upside, mobile two-line metrics); deleted dead `.coverage-*`, `.stock-*`, `.metric-*`, `.card-latest-link`, `.mobile-latest-*`, `.desk-grid/.desk-rail`, `.watched-mini-*` rules; replaced the home desk filter with a `/watchlist` filter (`data-watch-filter`).
- **Verification:** `ruff check .` clean; `pytest tests/ -q` (`34 passed`, incl. new `test_home_truncates_updates_and_watchlist`); Playwright `tests/e2e/alpha.mjs` against a local copy of the 7-company DB passed (desktop 1440×900, Chromium + WebKit mobile 390×844, new Home truncation / single-link / `/watchlist` filter checks); screenshots inspected for Home, Watchlist, and the `/latest` rail.
- **Deployed:** `62b1d31` pulled to `/opt/alpha` and `alpha.service` restarted; live `/`, `/watchlist`, `/latest`, `/health` return `200`, and `tests/e2e/alpha.mjs` against the live site passed (desktop, Chromium mobile, WebKit mobile).

## 2026-12-06 — Vertically center mobile rating label inside rating box

- **Fix (`alpha/static/css/alpha.css`):** Changed mobile `.rating-box` (`@media (max-width: 640px)`) from `align-items: baseline` to `align-items: center; flex-wrap: wrap;` with `gap: .45rem .65rem;` and `.rating-label, .rating-value { line-height: 1; }` so `"RATING"` aligns vertically in the center of the pill instead of sitting near the baseline of the larger serif rating value. (No architectural change to `docs/ERD.md`.)
- **Regression check (`tests/e2e/alpha.mjs`):** Added mobile Overview assertion verifying `.rating-label` vertical midpoint is within `3px` of `.rating-box` vertical midpoint (`ratingLabelOffset <= 3`).

## 2026-12-06 — Margin audit pass & dossier scrollspy fix

- **Mobile full-bleed & flattened nesting (`alpha/static/css/alpha.css`):** Removed outer mobile page gutters (`@media (max-width: 640px)` `.alpha-main { padding: 0 0 2.25rem; }`), made primary cards and `.mobile-toc-bar` full-bleed edge-to-edge with single-layer `12px` (`0.75rem`) padding, eliminated double/triple-nested side borders and padding inside `.conflict-grid`, `.overview-rail .updates-feed`, and `.responsive-table-wrap`, hid duplicate mobile dossier context chrome, and tightened list indentation/quote padding/filter chips. Expanded usable mobile content width from `304–340px` (`78–87%`) to `349–366px` (`89–94%` of `390px`).
- **Desktop full-card utilization (`alpha/static/css/alpha.css`):** Widened the outer layout container to `1600px` with tighter `clamp(0.75rem, 1.5vw, 1.25rem)` gutters and removed `34ch`–`78ch` line-width caps inside two-column cards so prose fills `1050px` (`73%` of `1440px`) aligned with full-width charts and tables, plus `1rem 1.05rem` card padding on `<= 1079px`.
- **Dossier scrollspy & sticky offset sync (`alpha/static/js/alpha.js`):** Replaced the narrow-band `IntersectionObserver` with a `rAF`-throttled scrollspy (`getBoundingClientRect().top <= subH + tocH + 36`) and added `load` sync for `--subnav-h` / `--mobile-toc-h` so mobile `#mobile-section-jump` accurately reflects the visible section.
- **Verification (`tests/e2e/alpha.mjs`):** Tightened desktop/mobile width assertions (`>= 900px` desktop dossier prose, `>= 350–355px` mobile cards/tables/prose), added WebKit scrollspy verification on `#company-overview` and `/nvda`, `/nvda/updates`, `/googl`, `/googl/updates` overflow sweeps. `ruff check .` (`All checks passed!`), `pytest tests/ -v` (`33 passed`), and local Playwright (`desktop`, `mobile`, `webkit-mobile`) all passed with inspected screenshots.

## 2026-12-06 — Fix WebKit/iOS mobile horizontal overflow on dossiers and updates

- **Root cause:** Unlike Chromium (which breaks bare URLs at `/`), WebKit/iOS Safari did not wrap long bare SEC EDGAR URLs inside `<a>` tags, stretching mobile pages to `766–835px` on a `390px` viewport (`/googl/dossier`, `/msft/dossier`, `/tsla/dossier`, `/uber/dossier`, and `/nvda/updates/2026-11-18-q3-fy2027-results-and-ceo-transition`) and creating an empty scrollable right margin.
- **CSS fix (`alpha/static/css/alpha.css`):** Added `overflow-wrap: break-word; overflow-wrap: anywhere;` to `.alpha-prose`, `.alpha-prose a`, `.alpha-prose code`, and mobile `.responsive-stack-table td`, `overflow-wrap: break-word;` on `.alpha-card`, `min-width: 0` on `.dossier-section-head > div`, block/single-column sizing on mobile `.responsive-stack-table`, and explicit `overflow-wrap: normal;` on `.alpha-table` (with `break-word` scoped to `.alpha-table a, .alpha-table code`) so horizontal financial matrices do not collapse columns.
- **Verification & E2E (`tests/e2e/alpha.mjs`):** Added `runWebKitMobilePass()` (`390×844` WebKit mobile across `/`, `/latest`, all 7 dossiers, and both NVDA update permalinks plus GOOGL URL-wrapping screenshots). `ruff check .` (`All checks passed!`), `pytest tests/ -v` (`33 passed`), and local Playwright (`desktop`, `mobile`, `webkit-mobile`) all passed with `0` horizontal overflow (`docSW=390, bodySW=390`).

## 2026-12-06 — Fix narrow prose table crushing & stack narrative tables on mobile

- Fixed `_is_numeric_cell` in `alpha/render.py` (`<= 18` chars) so parenthetical annotations like `$138.81 (-7.81% on Dec 4; -8.0% vs. Nov 18)` are not marked `class="num"` (`white-space: nowrap`) and allowed to crush adjacent prose columns.
- Added `_should_stack_on_mobile()` and prose column `min-width` classes (`cell-prose` / `cell-prose-lg`) in `alpha/render.py` and `alpha/static/css/alpha.css`; allowed non-numeric `thead th` to wrap naturally and stacked narrative Markdown tables into full-width field cards (`responsive-stack-table`) on `<= 720px` screens while preserving compact horizontal grids for financial matrices.
- Verified with `ruff check .`, `pytest tests/ -v` (`33 passed`, including `test_render_block_table_stacks_prose_tables_and_wraps_long_numeric_notes`), local Playwright e2e (`all passed` across desktop + mobile, inspected `alpha_mobile_update_detail.png` and `alpha_desktop_update_detail.png`).

## 2026-12-06 — UX, information architecture, and reader layout pass

- Navigation & IA cleanup (`base.html`, `_company_bar.html`, `routes.py`, `models.py`): removed `Atom Feed` from top navigation (kept in `<head>` and footer) in favor of two primary modes: **Watchlist** (`/`) and **Latest** (`/latest`).
- Watchlist & Latest pages (`home.html`, `latest.html`): put watched stock cards above the fold with explicit **Overview**, **Updates (N)**, and **Dossier · sections · charts** action buttons plus latest-update links beside a sticky desktop **Latest Across Watchlist** rail (`360px`) and a compact top mobile banner. Added `/latest` with combined ticker/impact chips, live search, and a Watched Stocks rail.
- Focused single-stock reading (`_company_bar.html`, `company_overview.html`, `company_updates.html`, `update_detail.html`, `company_dossier.html`): added a sticky company bar with a context-preserving ticker switcher across tabs, moved Overview's updates preview and Dossier TOC preview into a sticky desktop right rail, removed the repeated hero from Updates/Dossier, and fixed mobile Scenario cards and responsive stacked Signal/Assumption tables (`<= 720px`) to eliminate horizontal table scrolling.
- Margins & typography (`alpha.css`, `alpha.js`): widened desktop layout to `1440px`, tightened mobile outer gutters to `10px` (`0.625rem`) and card padding to `0.85rem 0.9rem`, kept `.alpha-prose` paragraphs at `76ch` with full-width tables/charts, and synced `--subnav-h` / `--mobile-toc-h` for sticky mobile Dossier jumps.
- Verification: `ruff check .` passed (`All checks passed!`), `pytest tests/ -v` passed (`32 passed`), local `tests/e2e/alpha.mjs` (`1440×900` desktop + `390×844` mobile across `/`, `/latest`, all 7 tickers, and ticker switcher) passed with inspected screenshots.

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
