# Alpha Company Folder Schema

Each company lives in a standalone folder outside the public Alpha repository:

```text
<ticker>/
  company.json
  synthesis.md
  dossier/
    01-company-research/
      00-document-scope-basis.md
      01-company-overview.md
      ...
    02-valuation-analysis/
      00-valuation-document-scope-basis.md
      01-executive-summary.md
      ...
  updates/
    2026-11-18-q3-fy2027-results-and-ceo-transition.md
    2026-11-11-ceo-investigation-and-share-price-decline.md
    2026-10-31-initiating-coverage.md
  charts/
    chart_01_stock_price_performance.png
```

## `company.json`

Required fields:
- `format`: `1`
- `ticker`: lowercase URL slug (`^[a-z0-9][a-z0-9-]{0,19}$`, e.g. `"nvda"`, `"spcx"`)
- `name`: full company name (`"NVIDIA Corporation"`)
- `thesis_one_liner`: 1–2 sentence executive thesis
- `initiated_at`: `YYYY-MM-DD`
- `updated_at`: `YYYY-MM-DD`

Recommended fields:
- `display_ticker`: uppercase ticker (`"NVDA"`)
- `exchange`: `"NASDAQ"` / `"NYSE"`
- `sector`: sector label
- `rating`: `"BUY"` | `"HOLD"` | `"SELL"` | `""`
- `rating_note`: short qualifier (`"Unchanged, higher risk"`)
- `price_target`, `prior_price_target`, `reference_price`, `reference_date` (`YYYY-MM-DD`), `upside`, `market_cap`, `valuation_method`, `valuation_range`
- `scenarios`: list of `{label, value, weight, note}`
- `signals`: list of `{id, signal, current_read, why_it_matters, falsifier}`
- `assumptions`: list of `{id, assumption, value, source_status, sensitivity, falsifier}`
- `active_conflicts`: list of `{title, bull_view, bear_view, status, resolution_trigger}`
- `open_questions`: list of `{id, priority, question, status, resolution, source}`

## Dossier Section Frontmatter (`dossier/<group>/<NN>-<slug>.md`)

```yaml
---
title: "2. Discounted Cash Flow Analysis"
slug: "discounted-cash-flow-analysis"
updated_at: "2026-11-18"
revision_note: "Rolled in Q3 actuals and Q4 guidance; kept 12.0% WACC."
---
```

## Update Frontmatter (`updates/YYYY-MM-DD-<slug>.md`)

```yaml
---
date: "2026-11-18"
title: "Q3 FY2027 results and CEO transition"
slug: "2026-11-18-q3-fy2027-results-and-ceo-transition"
type: "Earnings"           # Initiation | Earnings | Model Update | News | Valuation | Note
impact: "major"            # major | minor | no_change
summary: "1-2 sentence belief-change takeaway."
rating_after: "BUY"
price_target_after: "$280"
revised_sections: [executive-summary, discounted-cash-flow-analysis]
---
```

## Markdown & Validator Rules

- Supported blocks: headings (`#`–`####`), paragraphs, bullet/numbered lists (1 level of nested sub-items supported), blockquotes (`>`), GFM tables (`|...|`), horizontal rules (`---`), and chart figures (`![Caption](charts/file.png)`).
- Inline formatting: `**bold**`, `*italic*`, `` `code` ``, `[Label](https://...)` links, bare `https://...` URLs. Escaped `\*` stays literal. Raw HTML is escaped.
- Charts must be regular `.png`, `.jpg`, or `.jpeg` files inside `charts/` (no symlinks).
- **Privacy validator blocks** `/Users/`, `/home/`, Windows user paths, `*_vault`, `02-areas/`, `04-archive/`, `legacy_vault`, `file://`, and personal webmail addresses (`@gmail.com`, `@yahoo.com`, `@icloud.com`, `@outlook.com`, `@hotmail.com`, `@protonmail.com`, `@proton.com`).
