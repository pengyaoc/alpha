# Alpha — Product Requirements

> Public, sign-in-free application for living single-company equity research.

## 2026-12-08 — Alpha v1 (Standalone Public Equity Research Desk & Skill Integration)

### 1. Intent & Scope

**Alpha** is a standalone Flask + SQLite web application designed for living, rapidly updated single-company equity research.

- **Public & zero personal data:** Served publicly without sign-in, user accounts, cookies, portfolio holdings, share counts, trades, or private filesystem paths.
- **Single-company ticker slugs:** Each company uses its lowercase ticker (`/nvda`, `/googl`, `/meta`, `/msft`, `/spcx`, `/tsla`, `/uber`, or `/alpha/<ticker>` behind a reverse proxy).
- **Active reference & scanning:** Standard vertical scrolling layout built for fast `Cmd+F` search, tabular financial comparison, and chart zooming.
- **Typographic snapshot header:** Compact ticker snapshot header with authored valuation scenario strip (Bull/Base/Bear cards).
- **Two-speed content model:** Separates append-only dated **Updates** (reverse-chronological news, earnings, model revisions) from **Evergreen Dossier** sections revised in place, backed by a 30–60s **Overview & Signals** recovery view (`Current Model`, `P0 Signals & Falsifiers`, `Core Model Assumptions` with provenance pills, `Active Conflicts`, `Open Questions`).
- **Static-authored, agent-pushed:** No browser upload/edit UI and no server-side LLM calls. Agents author/refresh Markdown + YAML/JSON dossiers locally via `skills/alpha-research/` and publish via `python -m alpha.scripts.push_company`.

### 2. Information Architecture

#### 2a. Brand Identity

Signature alpha — a custom cream α on a rounded burgundy tile, paired with the serif Alpha wordmark. The same mark appears in the header, browser favicon, and saved-site icons, with SVG and ICO browser support and a 180px Apple touch icon. App metadata provides 192px and 512px icons; saved shortcuts open in the browser.

#### 2b. Navigation

- **Top navigation (`base.html`):** Three items — **Home** `/`, **Watchlist** `/watchlist`, **Updates** `/updates`. Atom feed stays advertised via `<link rel="alternate">` and footer link only.
- **Sticky Company Context Bar (`_company_bar.html`):** Pinned below the header across every company route with a context-preserving **Ticker Switcher**, rating/target badge, and **Overview** | **Updates** | **Dossier** tabs.

#### 2c. Pages

| Page | Route | Description |
|------|-------|-------------|
| **Home** | `GET /` | Two truncated panels side by side on desktop (≥1080px), stacked on mobile: **Latest Updates** (newest 6 notes) and **Watchlist** (5 most recently updated stocks). Each stock row is a single link to its Overview. |
| **Watchlist** | `GET /watchlist` | Every watched stock as one compact row (ticker, name, sector, dossier updated date, rating, 12M target, colored upside) with a live text filter. Mobile hides the column header and date. |
| **Updates** | `GET /updates` | Chronological cross-watchlist feed (up to 50 notes) with simultaneous **Stock** and **Impact** filter chips, live search, and revised-section jump links, in a single full-width column. |
| **Company Overview** | `GET /<ticker>` | Snapshot Hero (Bull/Base/Bear scenario cards), Current Model synthesis, P0 Signals & Falsifiers + Core Model Assumptions (responsive stacked cards on mobile), Active Conflicts, Open Questions, and a sticky right rail surfacing **Latest Updates** (top 3 + CTA) and **Inside the Dossier** (grouped section preview links + CTA). |
| **Company Updates** | `GET /<ticker>/updates` | Slim context header + filterable timeline beside a sticky Snapshot / Updates navigator rail. |
| **Update Detail** | `GET /<ticker>/updates/<slug>` | Full update article with prev/next navigation and revised-section pills linking to dossier anchors. |
| **Company Dossier** | `GET /<ticker>/dossier` | Grouped sticky TOC on desktop, sticky mobile jump bar under the company bar, scrollable sections with `#<slug>` anchors, `Updated` badges, comfortable `76ch` prose measure paired with full-width tables/charts, and click/tap-to-zoom chart lightbox. |
| **Atom Feed** | `GET /feed.xml` | Atom 1.0 feed (25 items) with personal-research / not-financial-advice `<subtitle>`. |
| **Health** | `GET /health` | JSON `{"status": "ok", "companies": N}` with `no-store` caching. |

#### 2d. Content Model

**Updates** (append-only, dated):
- Types: `Initiation`, `Earnings`, `Model Update`, `News`, `Valuation`, `Note`
- Impact levels: `major`, `minor`, `no_change`
- Each update can reference revised dossier sections via `revised_sections`

**Dossier** (evergreen, revised in-place):
- Grouped sections with ordinal ordering
- Each section has `updated_at` and optional `revision_note`
- Groups can be nested directories or flat files

**Overview** (derived, structured JSON):
- `scenarios`: Bull/Base/Bear valuation scenarios with weights
- `signals`: P0 watchlist items with falsifiers
- `assumptions`: Core model assumptions with provenance status (Verified, Estimate, Assumption, Derived)
- `active_conflicts`: Bull/bear dialectic items
- `open_questions`: Prioritized research questions

### 3. Acceptance Criteria

- Public requests to `/`, `/watchlist`, `/updates`, `/<ticker>`, `/<ticker>/updates`, `/<ticker>/dossier`, `/<ticker>/charts/<name>`, and `/feed.xml` return HTTP 200 without sign-in or `Set-Cookie` headers and never echo `X-Remote-Email` or leak private paths/emails.
- Desktop (1440×900) and mobile (390×844) views render without page-level horizontal overflow; all charts load and zoom cleanly in the lightbox.
- `push_company --dry-run` blocks invalid metadata, broken charts, or private path/email leaks.
- Chart route returns 404 for unknown tickers (not a server error).
- Uppercase ticker URLs redirect to canonical lowercase form.
- Atom feed includes personal-research disclaimer in `<subtitle>`.
- Site-wide footer disclaimer on every page states content is personal research, not financial advice.
- All `alpha/**/*.py` files parse cleanly under Python 3.11.
- `export_company` → `import_company` round-trip preserves `content_checksum` parity.

### 4. Privacy & Security Constraints

- **No personal data in published content:** Validation rejects local paths (`/Users/`, `/home/`, `C:\Users\`), vault references, `file://` URIs, and personal webmail addresses.
- **No identity leakage:** Response headers never echo `X-Remote-Email`; no `Set-Cookie` headers.
- **Safe HTML rendering:** All user-authored Markdown is escaped before rendering; links restricted to `http://`/`https://` only with `rel="noopener noreferrer"`.
- **Chart assets:** Only regular files (no symlinks) with valid image extensions from the `charts/` directory.
- **SQL safety:** Internal `_insert()` validates table names against `_KNOWN_TABLES`. All user-facing query parameters use parameterized queries.

### 5. Non-Goals

- User accounts, authentication, or authorization
- Browser-based content editing or upload
- Server-side LLM calls or AI-generated content
- Real-time data feeds or market data APIs
- Portfolio tracking, trade execution, or share counts
- Comments, reactions, or social features
