# Alpha — Product Requirements

> Public, sign-in-free application for living single-company equity research.

## 2026-12-06 — Alpha v1 (Standalone Public Equity Research Desk & Skill Integration)

### 1. Intent & Scope

**Alpha** is a standalone Flask + SQLite web application designed for living, rapidly updated single-company equity research.

- **Public & zero personal data:** Served publicly without sign-in, user accounts, cookies, portfolio holdings, share counts, trades, or private filesystem paths.
- **Single-company ticker slugs:** Each company uses its lowercase ticker (`/nvda`, `/googl`, `/meta`, `/msft`, `/spcx`, `/tsla`, `/uber`, or `/alpha/<ticker>` behind a reverse proxy).
- **Active reference & scanning:** Standard vertical scrolling layout built for fast `Cmd+F` search, tabular financial comparison, and chart zooming.
- **Typographic snapshot header:** Replaces book covers with a compact ticker snapshot header and authored valuation scenario strip.
- **Two-speed content model:** Separates append-only dated **Updates** (reverse-chronological news, earnings, model revisions) from **Evergreen Dossier** sections revised in place, backed by a 30–60s **Overview & Signals** recovery view (`Current Model`, `P0 Signals & Falsifiers`, `Core Model Assumptions` with provenance pills, `Active Conflicts`, `Open Questions`).
- **Static-authored, agent-pushed:** No browser upload/edit UI and no server-side LLM calls. Agents author/refresh Markdown + YAML/JSON dossiers locally via `skills/alpha-research/` and publish via `python -m alpha.scripts.push_company`.

### 2. Information Architecture

- **Brand identity:** Signature alpha — a custom cream α on a rounded burgundy tile, paired with the serif Alpha wordmark. The same mark appears in the header, browser favicon, and saved-site icons, with SVG and ICO browser support and a 180px Apple touch icon. App metadata provides 192px and 512px icons; saved shortcuts open in the browser.
- **Top navigation (`base.html`):** Three-item navigation (**Home** `/`, **Watchlist** `/watchlist`, **Updates** `/updates`); Atom feed stays advertised via `<link rel="alternate">` and the footer so top chrome stays uncluttered.
- **Home (`GET /` or `GET /alpha/`):** Two concise, truncated panels — **Latest Updates** (newest `HOME_UPDATE_LIMIT = 6` notes: date, ticker, Major flag, headline, 2-line summary, **All updates →**) and **Watchlist** (most recently updated `HOME_WATCHLIST_LIMIT = 5` stocks, **All N stocks →**). Side by side on desktop (`>= 1080px`), stacked updates-first on mobile. No per-stock Overview/Updates/Dossier button rows; each stock row is a single link to its Overview, where the company tabs live.
- **Watchlist (`GET /watchlist`):** Every watched stock as one compact row (ticker, name, sector, dossier updated date, rating, 12M target, colored upside) with a live filter; mobile hides the column header and date and stacks target over upside.
- **Updates (`GET /updates`):** Chronological cross-watchlist feed (up to 50 notes) with simultaneous **Stock** and **Impact** filter chips, live search, and revised-section jump links, in a single full-width column (no watched-stocks rail; stocks live on **Watchlist**).
- **Sticky Company Context Bar (`_company_bar.html`):** Pinned below the header across every company route (`/<ticker>`, `/<ticker>/updates`, `/<ticker>/updates/<slug>`, `/<ticker>/dossier`) with a context-preserving **Ticker Switcher**, rating/target badge, and **Overview** | **Updates** | **Dossier** tabs.
- **Company Views:**
  - `GET /<ticker>` — **Overview**: Snapshot Hero (clean Bull/Base/Bear scenario cards), Current Model synthesis, P0 Signals & Falsifiers + Core Model Assumptions (responsive stacked cards on mobile), Active Conflicts, Open Questions, and a sticky right rail surfacing **Latest Updates** (top 3 + CTA) and **Inside the Dossier** (grouped section preview links + CTA).
  - `GET /<ticker>/updates` & `GET /<ticker>/updates/<update_slug>` — **Updates**: Slim context header + filterable timeline / article reader beside a sticky Snapshot / Updates navigator rail.
  - `GET /<ticker>/dossier` — **Dossier**: Grouped sticky TOC on desktop, sticky mobile jump bar (`Section`) under the company bar, scrollable sections with `#<slug>` anchors, `Updated` badges, comfortable `76ch` prose measure paired with full-width tables/charts, and click/tap-to-zoom chart lightbox.
- **Feeds & Health:** `GET /feed.xml` (Atom 1.0 feed of recent updates, carrying a personal-research / not-financial-advice `<subtitle>`) and `GET /health`.
- **Site-wide legal disclaimer:** Every page displays a footer disclaimer (`.alpha-footer-disclaimer`) stating that all content is personal research prepared for informational and educational purposes only, is not financial, investment, legal, or tax advice, and is not a recommendation or solicitation to buy, sell, or hold any security, and that the author is not a registered investment adviser or broker-dealer, paired with an Atom `<subtitle>` disclaimer.

### 3. Acceptance Criteria

- Public requests to `/`, `/watchlist`, `/updates`, `/<ticker>`, `/<ticker>/updates`, `/<ticker>/dossier`, `/<ticker>/charts/<name>`, and `/feed.xml` return HTTP 200 without sign-in or `Set-Cookie` headers and never echo `X-Remote-Email` or leak private paths/emails.
- Desktop (1440×900) and mobile (390×844) views render without page-level horizontal overflow; all charts load and zoom cleanly in the lightbox; `push_company --dry-run` blocks invalid metadata, broken charts, or private path/email leaks.
