# Alpha — Engineering Reference

> Technical reference for the standalone Alpha public equity research application (`alpha/`).

## 1. Architecture & Isolation

- **Package & runtime:** Pure Python 3.11+ (`ast.parse(..., feature_version=(3, 11))` guarded by `tests/test_push_company.py`), Flask + Pillow + Gunicorn + Python stdlib.
- **Zero auth, zero user state:** No sign-in, no user database, no cookies. Reverse-proxy config (`deploy/alpha.conf`) sets `AuthType None`, `Require all granted`, and explicitly strips `X-Remote-Email`.
- **Web basics (`alpha/web.py`):** Provides `PrefixMiddleware` (honouring `X-Forwarded-Prefix`), `gzip_response` (compresses HTML/JSON >1 KB), and content-hashed `?v=` asset cache busting (`make_asset_v`).
- **Database & media (`alpha/models.py`, `alpha/media.py`):** Isolated SQLite database (`ALPHA_DB`, default `data/alpha.db`, WAL mode, foreign keys enabled) + content-addressed `MediaStore` (`ALPHA_MEDIA_DIR`, default `<db stem>-media/`, storing PNG/JPEG chart files by SHA-256).
- **Caching & headers:** `alpha/app_base.py` registers `default_public_headers` before `install_web_basics(app, 'ALPHA_STATIC_DIR_OVERRIDE')`. HTML/Atom responses default to `Cache-Control: public, max-age=300`, versioned static assets get `public, max-age=31536000, immutable`, and charts (`/<ticker>/charts/<name>`) return `ETag` + `304 Not Modified` support and `immutable` caching when `?v=<storage_key[:12]>` matches. Static fonts (`Figtree` WOFF2) and `css/base.css` live directly inside `alpha/static/` with no repository symlinks.

## 2. Database Schema, Queries & Routing (`alpha/models.py`, `alpha/routes.py`)

- `companies`: `id`, `ticker` (UNIQUE lowercase), `display_ticker`, `exchange`, `name`, `sector`, `rating`, `rating_note`, `price_target`, `prior_price_target`, `reference_price`, `reference_date`, `upside`, `market_cap`, `valuation_method`, `valuation_range`, `thesis_one_liner`, JSON columns (`synthesis_blocks`, `scenarios`, `signals`, `assumptions`, `active_conflicts`, `open_questions`), `initiated_at`, `updated_at`, `imported_at`, `content_checksum`.
- `list_companies()` & `get_company()` compute `update_count`, `section_count`, `section_words`, `image_count`, and latest update summary fields (`latest_update_title`, `latest_update_slug`, `latest_update_date`). `get_all_section_titles()` powers revised-section pills on `GET /latest`.
- `_build_company_context()` provides `watchlist`, grouped dossier `groups`, and `chart_count` across all company routes so `_company_bar.html` renders the sticky context bar, rating pill, and context-preserving `data-ticker-switcher` consistently.
- `alpha/static/js/alpha.js` measures `.company-subnav` (`--subnav-h`) and `.mobile-toc-bar` (`--mobile-toc-h`) dynamically to coordinate sticky TOC / mobile jump bar placement and `scroll-margin-top`, while handling unified filtering on `/latest` (`data-ticker-filter`, `data-impact-filter`, `data-latest-filter`).
- `updates`: `id`, `company_id` (CASCADE), `slug`, `published_date`, `title`, `update_type`, `impact`, `summary`, `rating_after`, `price_target_after`, `revised_sections` (JSON), `blocks` (JSON), `word_count`, `UNIQUE(company_id, slug)`. Indexed on `(published_date DESC, id DESC)`.
- `sections`: `id`, `company_id` (CASCADE), `ordinal`, `group_slug`, `group_title`, `slug`, `title`, `updated_at`, `revision_note`, `blocks` (JSON), `word_count`, `UNIQUE(company_id, slug)`, `UNIQUE(company_id, ordinal)`.
- `images`: `id`, `company_id` (CASCADE), `name`, `mime`, `width`, `height`, `storage_key`, `UNIQUE(company_id, name)`.

## 3. Folder Format, Parser & Renderer (`alpha/format.py`, `alpha/render.py`)

- **Stdlib-only Markdown & frontmatter parser (`alpha/format.py`):** Zero external YAML/Markdown/HTML-sanitizer dependencies. Parses minimal YAML frontmatter (scalars and inline/multi-line lists) and Markdown into structured blocks (`h`, `p`, `ul`, `ol` with 1-level nested `sub` items, `quote`, `table` with column alignments, `image`, `hr`). Preserves `**bold**`, `*italic*`, `` `code` ``, external `[label](https://...)` links, bare URLs, and literal footnote asterisks.
- **Privacy & asset validation (`validate_company`):** Blocks local user paths (`/Users/`, `/home/`, Windows user dirs), vault paths (`*_vault`, `02-areas/`, `04-archive/`, `legacy_vault`), `file://` URIs, and personal webmail addresses across all JSON and Markdown files; verifies all referenced `charts/*` files exist as regular `.png`/`.jpg`/`.jpeg` images readable by Pillow.
- **Safe HTML renderer (`alpha/render.py`, `alpha/static/css/alpha.css`):** Escapes all HTML before inline token formatting, restricts links to `http://`/`https://` (`target="_blank" rel="noopener noreferrer"`), keeps `.num` `nowrap` limited to short numeric tokens (`<= 18` chars), tags wide prose columns (`cell-prose`/`cell-prose-lg` min-widths), automatically emits `responsive-stack-table` + `data-label` cards for narrative/prose tables on narrow mobile screens while keeping multi-year numeric matrices in horizontal `.table-wrap` containers, renders provenance `.status-pill` badges, and emits chart `<button class="alpha-chart-trigger">` elements wired to the progressive lightbox in `alpha/static/js/alpha.js`. In `alpha/static/css/alpha.css`, `.alpha-prose`, `.alpha-prose a`, `.alpha-prose code`, and mobile `.responsive-stack-table td` apply `overflow-wrap: break-word; overflow-wrap: anywhere;` so long bare SEC EDGAR URLs wrap cleanly in WebKit/iOS Safari without widening the mobile viewport, while `.alpha-table` explicitly resets `overflow-wrap: normal;` (with `break-word` scoped to `.alpha-table a, .alpha-table code`) to prevent auto-layout financial matrices from collapsing columns.

## 4. Publishing & Export Tooling

- `alpha/scripts/push_company.py`: validates and imports locally (`--dry-run`, `--db`) or pushes straight to a VM (`--deploy`, `--replace`) via `alpha/scripts/push_remote.py` (invoking `<repo_root>/.venv/bin/python` or `ALPHA_VM_PYTHON` and checking the SQLite path as `ALPHA_VM_SERVICE_USER`) and `alpha/scripts/media_transfer.py` (snapshot backup, SHA-256 tarball upload, remote import as service user, `check_integrity()`, HTTP 200 smoke checks on `/health` and `/<ticker>`).
- `alpha/scripts/export_company.py`: exports a stored company (`<ticker>`) from `AlphaDatabase` + `MediaStore` back to a validated authoring folder (`company.json`, `synthesis.md`, `dossier/`, `updates/`, `charts/`), reconstructing YAML frontmatter and Markdown tables/blocks with exact `content_checksum` parity for incremental agent refreshes.

## 5. Skill, Deployment & Verification

- `skills/alpha-research/`: agent skill + schema/playbook references (`SKILL.md`, `references/alpha-folder-format.md`, `references/incremental-update-playbook.md`).
- `deploy/`: `alpha.conf` (Apache, using `disablereuse=On retry=0` on `ProxyPass` to avoid stale pooled Gunicorn keep-alive resets during 35-chart HTTP/2 dossier bursts), `alpha.service` (system unit `/etc/systemd/system/alpha.service` under user `alpha` on port `5004`), `alpha.env.example`, `deploy.local.env.example`, `gunicorn_config.py` (`backlog = 128`), and `RUNBOOK.md`.
- Tests: `tests/` (`test_format.py`, `test_render.py`, `test_models.py`, `test_push_company.py`, `test_export_company.py`, `test_routes.py`, `test_web.py`) and Playwright `tests/e2e/alpha.mjs` (Chromium desktop 1440×900 + Chromium mobile 390×844 + WebKit mobile 390×844 overflow checks).
