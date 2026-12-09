# Alpha — Engineering Reference

> Technical reference for the standalone Alpha public equity research application (`alpha/`).

## 1. Architecture & Isolation

- **Package & runtime:** Pure Python 3.11+ (`ast.parse(..., feature_version=(3, 11))` guarded by `tests/test_push_company.py`), Flask + Pillow + Gunicorn + Python stdlib. Zero JS bundler, zero Node runtime in production.
- **Zero auth, zero user state:** No sign-in, no user database, no cookies. Reverse-proxy config (`deploy/alpha.conf`) sets `AuthType None`, `Require all granted`, and explicitly strips `X-Remote-Email`.
- **App entry points:** `alpha/app.py` holds `create_app()` and the local dev server (`python -m alpha.app`); `alpha/app_prod.py` is the gunicorn target (`alpha.app_prod:app`).
- **Web basics (`alpha/web.py`):** Provides `PrefixMiddleware` (honouring `X-Forwarded-Prefix`), `gzip_response` (compresses HTML/JSON >1 KB), the shared `CACHE_DEFAULT` / `CACHE_IMMUTABLE` header values, and content-hashed `?v=` asset cache busting (`make_asset_v`, CRC32 cached per file and recomputed only when its mtime/size changes).
- **Database & media (`alpha/models.py`, `alpha/media.py`):** Isolated SQLite database (`ALPHA_DB`, default `data/alpha.db`, WAL mode, foreign keys enabled) + content-addressed `MediaStore` (`ALPHA_MEDIA_DIR`, default `<db stem>-media/`, storing PNG/JPEG chart files by SHA-256). `MediaStore` is fully type-annotated, writes atomically via `NamedTemporaryFile` + `os.replace`, and fsyncs both file and directory entries before returning a storage key.
- **Brand assets (`alpha/static/brand/`):** `mark.svg` is the font-independent vector source shared by the header and SVG favicon. Raster exports: `favicon.ico` (16/32/48px), opaque `apple-touch-icon.png` (180px), `icon-192.png` / `icon-512.png`. `site.webmanifest` uses relative paths to support both `/` and reverse-proxied `/alpha/`. All template asset URLs use `url_for('static', ...)` plus `asset_v()` for prefix support and cache invalidation.

## 2. Database Schema (Entity-Relationship Diagram)

```
┌────────────────────────────────────────────────────────┐
│ companies                                              │
├────────────────────────────────────────────────────────┤
│ PK  id              INTEGER AUTOINCREMENT              │
│ UQ  ticker          TEXT NOT NULL                      │
│     display_ticker  TEXT NOT NULL                      │
│     exchange        TEXT NOT NULL DEFAULT ''            │
│     name            TEXT NOT NULL                      │
│     sector          TEXT NOT NULL DEFAULT ''            │
│     rating          TEXT NOT NULL DEFAULT ''            │
│     rating_note     TEXT NOT NULL DEFAULT ''            │
│     price_target    TEXT NOT NULL DEFAULT ''            │
│     prior_price_target TEXT NOT NULL DEFAULT ''         │
│     reference_price TEXT NOT NULL DEFAULT ''            │
│     reference_date  TEXT NOT NULL DEFAULT ''            │
│     upside          TEXT NOT NULL DEFAULT ''            │
│     market_cap      TEXT NOT NULL DEFAULT ''            │
│     valuation_method TEXT NOT NULL DEFAULT ''           │
│     valuation_range TEXT NOT NULL DEFAULT ''            │
│     thesis_one_liner TEXT NOT NULL                      │
│     synthesis_blocks TEXT(JSON) NOT NULL DEFAULT '[]'   │
│     scenarios       TEXT(JSON) NOT NULL DEFAULT '[]'    │
│     signals         TEXT(JSON) NOT NULL DEFAULT '[]'    │
│     assumptions     TEXT(JSON) NOT NULL DEFAULT '[]'    │
│     active_conflicts TEXT(JSON) NOT NULL DEFAULT '[]'   │
│     open_questions  TEXT(JSON) NOT NULL DEFAULT '[]'    │
│     initiated_at    TEXT NOT NULL                       │
│     updated_at      TEXT NOT NULL                       │
│     imported_at     TEXT NOT NULL                       │
│     content_checksum TEXT NOT NULL                      │
└────────────────┬───────────────────────────────────────┘
                 │ 1
                 │
        ┌────────┴────────┬──────────────────┐
        │ N               │ N                │ N
┌───────┴──────────┐ ┌────┴───────────┐ ┌────┴──────────┐
│ updates          │ │ sections       │ │ images        │
├──────────────────┤ ├────────────────┤ ├───────────────┤
│ PK id            │ │ PK id          │ │ PK id         │
│ FK company_id    │ │ FK company_id  │ │ FK company_id │
│ UQ (company_id,  │ │ UQ (company_id,│ │ UQ (company_id│
│    slug)         │ │    slug)       │ │    ,name)     │
│    slug          │ │ UQ (company_id,│ │    name       │
│    published_date│ │    ordinal)    │ │    mime       │
│    title         │ │    ordinal     │ │    width      │
│    update_type   │ │    group_slug  │ │    height     │
│    impact        │ │    group_title │ │    storage_key │
│    summary       │ │    slug        │ └───────────────┘
│    rating_after  │ │    title       │        │
│    price_target_ │ │    updated_at  │        │ storage_key
│      after       │ │    revision_   │        ▼
│    revised_      │ │      note      │ ┌───────────────┐
│      sections(J) │ │    blocks(JSON)│ │ MediaStore    │
│    blocks(JSON)  │ │    word_count  │ │ (filesystem)  │
│    word_count    │ └────────────────┘ ├───────────────┤
└──────────────────┘                    │ <root>/<ab>/  │
                                        │   <sha256hex> │
IDX: idx_updates_published              │ (content-     │
  ON updates(published_date             │  addressed)   │
     DESC, slug DESC)                   └───────────────┘
```

### Design decisions

- **Display strings, not parsed numbers:** Prices, dates, percentages, and ratings are stored as authored text strings. This preserves formatting fidelity (e.g. `$3.65T`, `+85.5%`) without needing a currency/number parser.
- **JSON columns:** `synthesis_blocks`, `scenarios`, `signals`, `assumptions`, `active_conflicts`, `open_questions`, `revised_sections`, and `blocks` are stored as JSON text. Decoded on read by `_decode()`.
- **Content-addressed media:** Chart images are SHA-256 hashed and stored in `MediaStore` (filesystem: `<root>/<first-two-hex>/<full-hex>`). The database `images` table maps `(company_id, name)` to a `storage_key`. Deduplication is automatic.
- **Atomic upsert:** `import_company()` persists chart media *before* the SQLite transaction, then in one `BEGIN IMMEDIATE` transaction upserts the company row and replaces all its sections, updates, and images. The company `id` stays stable across re-imports (preserving permalinks and foreign keys).
- **Computed fields:** `list_companies()` and `get_company()` add `update_count` and `section_count` via correlated subqueries. `word_count` is computed at import time from parsed blocks.
- **Integrity:** `check_integrity()` runs `PRAGMA quick_check` and `PRAGMA foreign_key_check`. Foreign keys are enforced (`PRAGMA foreign_keys = ON`) with `ON DELETE CASCADE`.
- **Table name validation:** `_insert()` asserts the table name against `_KNOWN_TABLES` to prevent misuse.

## 3. Folder Format, Parser & Renderer

### 3a. Folder Format

```
<ticker>/
  company.json          # Metadata: ticker, name, rating, scenarios, signals, etc.
  synthesis.md          # Current Model prose (no frontmatter required)
  dossier/
    <NN-group-slug>/    # Numbered group directories
      group.json        # {"title": "..."} (optional; derived from dir name)
      <NN-section>.md   # Frontmatter: title, slug, updated_at, revision_note
    (or flat *.md)      # Falls back to single "Dossier" group
  updates/
    <slug>.md           # Frontmatter: date, title, type, impact, summary, etc.
  charts/
    <name>.png|.jpg     # Referenced as `![caption](charts/<name>)` in Markdown
```

### 3b. Stdlib-only Parser (`alpha/format.py`)

Zero external YAML/Markdown/HTML-sanitizer dependencies:

- **Frontmatter:** Parses minimal YAML (scalars, inline `[a, b]` lists, multi-line `- item` lists) between `---` delimiters.
- **Markdown blocks:** `h` (clamped to 2–4), `p`, `ul`, `ol` (with 1-level nested `sub` items), `quote`, `table` (with column alignments), `image`, `hr`.
- **Inline tokens:** `**bold**`, `*italic*`, `` `code` ``, `[label](url)` links, bare `https://...` URLs, escaped literal asterisks (`\*`).
- **Privacy validation (`validate_company`):** Blocks local user paths (`/Users/`, `/home/`, Windows user dirs), vault paths (`*_vault`, `02-areas/`, `04-archive/`, `legacy_vault`), `file://` URIs, and personal webmail addresses across all JSON and Markdown content.
- **Asset validation:** Requires image paths of the form `charts/<file>` (enforced by `chart_name()`), verifies files exist as regular `.png`/`.jpg`/`.jpeg` images readable by Pillow, and rejects symlinks.
- **Update type normalization:** Aliases like `model_update` and `model update` are mapped to canonical `Model Update` via `_UPDATE_TYPE_ALIASES`.

### 3c. Safe HTML Renderer (`alpha/render.py`)

- Escapes all HTML before inline token formatting.
- Restricts links to `http://`/`https://` only (`target="_blank" rel="noopener noreferrer"`).
- **Tables:** Numeric cells get `.num` class (short tokens ≤18 chars matching `_NUM_CELL_RE`). Wide prose columns tagged `cell-prose`/`cell-prose-lg`. Narrative tables auto-emit `responsive-stack-table` + `data-label` for mobile card layout. Provenance columns render `.status-pill` badges (Verified, Estimate, Assumption, Derived).
- **Charts:** Emits `<button class="alpha-chart-trigger">` elements with `data-chart-src` and `data-chart-caption` for the progressive lightbox. Versioned URLs use `?v=<storage_key[:12]>`.

## 4. Routing & Query Layer (`alpha/routes.py`)

### Routes

| Method | Path | Handler | Description |
|--------|------|---------|-------------|
| GET | `/` | `home()` | Truncated Latest Updates + Watchlist panels |
| GET | `/watchlist` | `watchlist()` | Full stock list with live filter |
| GET | `/updates` | `updates()` | Cross-watchlist feed (50 items) with filter chips |
| GET | `/health` | `health()` | JSON health check (`no-store`) |
| GET | `/feed.xml` | `atom_feed()` | Atom 1.0 feed (25 items) |
| GET | `/<ticker>` | `company_overview()` | Overview: scenarios, signals, assumptions |
| GET | `/<ticker>/updates` | `company_updates()` | Per-company update timeline |
| GET | `/<ticker>/updates/<slug>` | `update_detail()` | Single update article with prev/next nav |
| GET | `/<ticker>/dossier` | `company_dossier()` | Grouped dossier sections with TOC |
| GET | `/<ticker>/charts/<name>` | `company_chart()` | Chart image with ETag + conditional 304 |

### Middleware & hooks

- `_canonical_lowercase_ticker`: `before_request` hook redirects non-lowercase ticker URLs to lowercase.
- `_company_context()`: Loads company (or 404) + sections, updates, images, groups, section_titles, chart_url_fn, and watchlist for all company routes.
- `default_public_headers`: Sets `X-Content-Type-Options: nosniff`, `Referrer-Policy: same-origin`, versioned static caching.

### Caching strategy

| Resource | Cache-Control |
|----------|---------------|
| HTML/JSON pages | `public, max-age=300` |
| Versioned static assets (`?v=<crc32>`) | `public, max-age=31536000, immutable` |
| Versioned chart images (`?v=<key[:12]>`) | `public, max-age=31536000, immutable` |
| Unversioned charts | `public, max-age=300` + ETag/304 |
| `/health` | `no-store` |

## 5. Publishing & Export Tooling

### Scripts

| Script | Purpose |
|--------|---------|
| `push_company.py` | Validate + import locally (`--dry-run`, `--db`) or deploy to VM (`--deploy`, `--replace`) |
| `push_remote.py` | SSH/SCP to VM: tarball upload, remote import as service user, integrity check, HTTP smoke test |
| `export_company.py` | Export company from SQLite back to authoring folder (round-trip with `content_checksum` parity) |
| `media_transfer.py` | Metadata backup (`backup`), orphan media pruning (`prune` with 24h grace period) |

### Deployment flow (`push_remote.py`)

1. Tar and upload company folder via `gcloud compute scp`
2. Verify SHA-256 integrity after upload
3. If DB exists and ticker is live, require `--replace`; take metadata backup first
4. Unpack as service user, run `push_company` on VM
5. Run `check_integrity()` on live DB
6. HTTP 200 smoke checks on `/health` and `/<ticker>`

## 6. Client-Side Behavior (`alpha/static/js/alpha.js`)

- Measures `.company-subnav` and `.mobile-toc-bar` heights as CSS custom properties
- Dossier scrollspy via `requestAnimationFrame`-throttled `getBoundingClientRect().top` checks
- Keeps `#mobile-section-jump` and `.dossier-toc` links in sync on desktop and mobile
- `/watchlist` live filter via `data-watch-filter`
- `/updates` unified filtering: `data-ticker-filter`, `data-impact-filter`, `data-latest-filter`
- Chart lightbox: click/tap `alpha-chart-trigger` buttons

## 7. Testing & Verification

- **Unit tests (`tests/`):** Shared sample-company fixture in `tests/helpers.py`. Tests cover format parsing, rendering, models, routes, push/export scripts, and web middleware. 39 tests total.
- **Python 3.11 compatibility:** `test_vm_python_311_syntax_compatibility` parses all `alpha/**/*.py` files with `feature_version=(3, 11)`.
- **E2E tests (`tests/e2e/alpha.mjs`):** Playwright Chromium desktop (1440×900) + mobile (390×844) + WebKit mobile overflow, full-bleed width, and scrollspy checks.
- **Deployment verification:** `push_remote.py` runs integrity checks and HTTP smoke tests on the live VM after every deployment.

## 8. Deployment Infrastructure (`deploy/`)

- `alpha.conf`: Apache reverse-proxy (`ProxyPass /alpha/` with `disablereuse=On retry=0`)
- `alpha.service`: Systemd unit under user `alpha` on port 5004
- `gunicorn_config.py`: `backlog = 128`
- `deploy.local.env.example`: Template for VM connection settings
- `RUNBOOK.md`: Operational procedures
