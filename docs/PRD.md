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

- **Coverage Desk (`GET /` or `GET /alpha/`):** Live client-side filter, **Recent Updates** stream across covered companies, and **Coverage Universe** table (ticker, company/sector, rating, 12M target, reference price & date, upside, one-line thesis, updated date, direct jump links).
- **Company Tabs:**
  - `GET /<ticker>` — **Overview & Signals**: Snapshot header, Current Model synthesis, P0 Signals & Falsifiers, Model Assumptions (`Verified`, `Estimate`, `Assumption`, or `Derived`), Active Conflicts, Open Questions, and top 3 recent updates.
  - `GET /<ticker>/updates` — **Updates**: Filterable (`All` / `Major` / `Minor` / `No Change`) reverse-chronological timeline linking to permalinks and revised dossier sections.
  - `GET /<ticker>/updates/<update_slug>` — **Update Permalink**: Full dated analysis with tables, zoomable charts, revised-section links, and prev/next navigation.
  - `GET /<ticker>/dossier` — **Dossier**: Grouped sticky TOC on desktop, jump-to-section bar on mobile, scrollable sections with `#<slug>` anchor links, `Updated` badges, financial tables, and click/tap-to-zoom chart lightbox.
- **Feeds & Health:** `GET /feed.xml` (Atom 1.0 feed of recent updates, carrying a personal-research / not-financial-advice `<subtitle>`) and `GET /health`.
- **Site-wide legal disclaimer:** Every page displays a footer disclaimer (`.alpha-footer-disclaimer`) stating that all content is personal research prepared for informational and educational purposes only, is not financial, investment, legal, or tax advice, and is not a recommendation or solicitation to buy, sell, or hold any security, and that the author is not a registered investment adviser or broker-dealer, paired with an Atom `<subtitle>` disclaimer.

### 3. Acceptance Criteria

- Public requests to `/`, `/<ticker>`, `/<ticker>/updates`, `/<ticker>/dossier`, `/<ticker>/charts/<name>`, and `/feed.xml` return HTTP 200 without sign-in or `Set-Cookie` headers and never echo `X-Remote-Email` or leak private paths/emails.
- Desktop (1440×900) and mobile (390×844) views render without page-level horizontal overflow; all charts load and zoom cleanly in the lightbox; `push_company --dry-run` blocks invalid metadata, broken charts, or private path/email leaks.
