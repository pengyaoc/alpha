# Alpha — Engineering Reference

> Technical reference for the standalone Alpha public equity research application (`alpha/`).

## 1. Architecture & Isolation

- **Package & runtime:** Pure Python 3.11+ (`ast.parse(..., feature_version=(3, 11))` guarded by `tests/test_push_company.py`), Flask + Pillow + Gunicorn + Python stdlib.
- **Zero auth, zero user state:** No sign-in, no user database, no cookies. Reverse-proxy config (`deploy/alpha.conf`) sets `AuthType None`, `Require all granted`, and explicitly strips `X-Remote-Email`.
- **Web basics (`alpha/web.py`):** Provides `PrefixMiddleware` (honouring `X-Forwarded-Prefix`), `gzip_response` (compresses HTML/JSON >1 KB), and content-hashed `?v=` asset cache busting (`make_asset_v`).
- **Database & media (`alpha/models.py`, `alpha/media.py`):** Isolated SQLite database (`ALPHA_DB`, default `data/alpha.db`, WAL mode, foreign keys enabled) + content-addressed `MediaStore` (`ALPHA_MEDIA_DIR`, default `<db stem>-media/`, storing PNG/JPEG chart files by SHA-256).
- **Caching & headers:** `alpha/app_base.py` registers `default_public_headers` before `install_web_basics(app, 'ALPHA_STATIC_DIR_OVERRIDE')`. HTML/Atom responses default to `Cache-Control: public, max-age=300`, versioned static assets get `public, max-age=31536000, immutable`, and charts (`/<ticker>/charts/<name>`) return `ETag` + `304 Not Modified` support and `immutable` caching when `?v=<storage_key[:12]>` matches. Static fonts (`Figtree` WOFF2) and `css/base.css` live directly inside `alpha/static/` with no repository symlinks.

## 2. Database Schema (`alpha/models.py`)

- `companies`: `id`, `ticker` (UNIQUE lowercase), `display_ticker`, `exchange`, `name`, `sector`, `rating`, `rating_note`, `price_target`, `prior_price_target`, `reference_price`, `reference_date`, `upside`, `market_cap`, `valuation_method`, `valuation_range`, `thesis_one_liner`, JSON columns (`synthesis_blocks`, `scenarios`, `signals`, `assumptions`, `active_conflicts`, `open_questions`), `initiated_at`, `updated_at`, `imported_at`, `content_checksum`.
- `updates`: `id`, `company_id` (CASCADE), `slug`, `published_date`, `title`, `update_type`, `impact`, `summary`, `rating_after`, `price_target_after`, `revised_sections` (JSON), `blocks` (JSON), `word_count`, `UNIQUE(company_id, slug)`. Indexed on `(published_date DESC, id DESC)`.
- `sections`: `id`, `company_id` (CASCADE), `ordinal`, `group_slug`, `group_title`, `slug`, `title`, `updated_at`, `revision_note`, `blocks` (JSON), `word_count`, `UNIQUE(company_id, slug)`, `UNIQUE(company_id, ordinal)`.
- `images`: `id`, `company_id` (CASCADE), `name`, `mime`, `width`, `height`, `storage_key`, `UNIQUE(company_id, name)`.

## 3. Folder Format, Parser & Renderer (`alpha/format.py`, `alpha/render.py`)

- **Stdlib-only Markdown & frontmatter parser (`alpha/format.py`):** Zero external YAML/Markdown/HTML-sanitizer dependencies. Parses minimal YAML frontmatter (scalars and inline/multi-line lists) and Markdown into structured blocks (`h`, `p`, `ul`, `ol` with 1-level nested `sub` items, `quote`, `table` with column alignments, `image`, `hr`). Preserves `**bold**`, `*italic*`, `` `code` ``, external `[label](https://...)` links, bare URLs, and literal footnote asterisks.
- **Privacy & asset validation (`validate_company`):** Blocks local user paths (`/Users/`, `/home/`, Windows user dirs), vault paths (`*_vault`, `02-areas/`, `04-archive/`, `legacy_vault`), `file://` URIs, and personal webmail addresses across all JSON and Markdown files; verifies all referenced `charts/*` files exist as regular `.png`/`.jpg`/`.jpeg` images readable by Pillow.
- **Safe HTML renderer (`alpha/render.py`):** Escapes all HTML before inline token formatting, restricts links to `http://`/`https://` (`target="_blank" rel="noopener noreferrer"`), wraps tables in `.table-wrap` with `.num` tabular alignment and provenance `.status-pill` badges, and emits chart `<button class="alpha-chart-trigger">` elements wired to the progressive lightbox in `alpha/static/js/alpha.js`.

## 4. Publishing & Export Tooling

- `alpha/scripts/push_company.py`: validates and imports locally (`--dry-run`, `--db`) or pushes straight to a VM (`--deploy`, `--replace`) via `alpha/scripts/push_remote.py` (invoking `<repo_root>/.venv/bin/python` or `ALPHA_VM_PYTHON` and checking the SQLite path as `ALPHA_VM_SERVICE_USER`) and `alpha/scripts/media_transfer.py` (snapshot backup, SHA-256 tarball upload, remote import as service user, `check_integrity()`, HTTP 200 smoke checks on `/health` and `/<ticker>`).
- `alpha/scripts/export_company.py`: exports a stored company (`<ticker>`) from `AlphaDatabase` + `MediaStore` back to a validated authoring folder (`company.json`, `synthesis.md`, `dossier/`, `updates/`, `charts/`), reconstructing YAML frontmatter and Markdown tables/blocks with exact `content_checksum` parity for incremental agent refreshes.

## 5. Skill, Deployment & Verification

- `skills/alpha-research/`: agent skill + schema/playbook references (`SKILL.md`, `references/alpha-folder-format.md`, `references/incremental-update-playbook.md`).
- `deploy/`: `alpha.conf` (Apache, using `disablereuse=On retry=0` on `ProxyPass` to avoid stale pooled Gunicorn keep-alive resets during 35-chart HTTP/2 dossier bursts), `alpha.service` (system unit `/etc/systemd/system/alpha.service` under user `alpha` on port `5004`), `alpha.env.example`, `deploy.local.env.example`, `gunicorn_config.py` (`backlog = 128`), and `RUNBOOK.md`.
- Tests: `tests/` (`test_format.py`, `test_render.py`, `test_models.py`, `test_push_company.py`, `test_export_company.py`, `test_routes.py`, `test_web.py`) and Playwright `tests/e2e/alpha.mjs` (desktop 1440×900 + mobile 390×844).
