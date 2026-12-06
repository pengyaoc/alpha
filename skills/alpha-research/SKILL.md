---
name: alpha-research
description: Create and incrementally maintain single-company equity research dossiers for Alpha (/alpha). Bridges Claude's equity-research plugin (initiating-coverage, earnings-analysis, model-update, thesis-tracker) with progressive dossier updates, signal/falsifier tracking, privacy validation, and CLI publishing. Use when initiating a new company for Alpha, refreshing coverage after earnings or news, or updating valuation and thesis sections.
---

# Alpha Equity Research Workflow

Publish and maintain living single-company equity research on **Alpha** (`https://example.com/alpha/<ticker>`).

Alpha is **public, sign-in free, and personal-data free**:
- **Never** include portfolio holdings, share counts, personal trades, brokerage info, personal emails, or private paths (`/Users/...`, vault paths like `02-areas/...` or `04-archive/...`).
- **One ticker slug per company** (lowercase, e.g., `nvda`, `tsla`, `spcx`, `uber`, `googl`, `meta`, `msft`).
- **Two-speed structure:** an **Updates** stream (append-only, newest first) paired with a modular **Evergreen Dossier** (`dossier/`), **Current Model** (`synthesis.md`), and **Signals / Assumptions / Conflicts / Open Questions** (`company.json`).

Read [references/alpha-folder-format.md](references/alpha-folder-format.md) for the exact folder schema and [references/incremental-update-playbook.md](references/incremental-update-playbook.md) for the progressive research discipline.

---

## Workflow A: New Company Initiation → Alpha

Plug directly into the user's institutional initiation pipeline (`/equity-research:initiating-coverage <TICKER>` and vault template `.agents/skills/_shared/initiating-coverage/`):

1. **Run the 5 initiation tasks** in the vault (`<company>/` — research document, Excel financial model recalculated with LibreOffice, valuation analysis, 25–35 charts at ≤1600 px wide RGB PNG, and DOCX if requested). When the user instructs chaining all tasks back-to-back, execute Tasks 1–5 without stopping.
2. **Build the Alpha staging folder** (never inside the public Alpha git repo):
   - `company.json`: metadata, rating (`BUY > +15%`, `SELL < -10%`, `HOLD` in between), 12M target, reference price + date, upside, valuation scenarios, P0 `signals`, `assumptions` (with `source_status`: `Verified | Estimate | Assumption | Derived`), `active_conflicts`, and `open_questions`.
   - `synthesis.md`: concise 30–60s Current Model summary (what we believe today + what could break it).
   - `dossier/01-company-research/` and `dossier/02-valuation-analysis/`: split sections into ordered Markdown files (`00-...md`, `01-...md`, ...) with frontmatter (`title`, `slug`, `updated_at`), attaching every chart (`![Figure N: <Title>](charts/<file>.png)`) in the section it illustrates. Omit boilerplate `TABLE OF CONTENTS` sections. Do **not** generate a 2:3 book cover.
   - `updates/<date>-initiating-coverage.md`: initial `type: "Initiation"`, `impact: "major"` entry.
   - `charts/`: visually inspect every chart PNG before publishing; fix broken charts in `make_charts.py` rather than skipping.
3. **Strip vault images after publishing** (per vault policy: keep text, `make_charts.py`, and model/data in the vault; trash scratch chart zips/PNGs after Alpha deploy).
4. **Validate and publish**:
   ```bash
   .venv/bin/python -m alpha.scripts.push_company <staging-dir> --dry-run
   # Local preview:
   .venv/bin/python -m alpha.scripts.push_company <staging-dir>
   PORT=5004 .venv/bin/python -m alpha.app
   # Live VM publish:
   .venv/bin/python -m alpha.scripts.push_company <staging-dir> --deploy
   ```

---

## Workflow B: Incremental Company Refresh → Alpha

Plug into `/equity-research:earnings-analysis`, `/equity-research:model-update`, and `/equity-research:thesis-tracker` using progressive dossier rules:

1. **Load current state first:** If no local `<staging-dir>` exists yet, reconstruct it directly from `alpha.db` with `export_company`:
   ```bash
   .venv/bin/python -m alpha.scripts.export_company <ticker> <staging-dir> [--db PATH] [--media-dir PATH]
   ```
   Read `company.json`, `synthesis.md`, recent `updates/`, and relevant `dossier/` sections alongside the vault Excel model (`<company>-financial-model-*.xlsx`).
2. **Gather & verify primary sources before writing:**
   - **SEC filings (`data.sec.gov/submissions/CIK<10-digit>.json`):** Check recent `10-K`, `10-Q`, `8-K`, and `NT 10-Q` (`12b-25`) filings directly from EDGAR with a standard script `User-Agent`, reading primary filing text rather than relying solely on press summaries.
   - **Market price & dilution check:** Pull the latest adjusted daily close (`query1.finance.yahoo.com/v8/finance/chart/<TICKER>`) and verify market cap vs. latest diluted share count.
3. **Triage the trigger before writing:** Classify new earnings, filings, news, or price action into one of three impact tiers:
   - `no_change`: routine noise or confirms existing range without shifting estimates or thesis; answer verbally without churning files unless the user asks to log a note.
   - `minor`: new factual data point, filing citation, closing/opening an `open_question`, or clarifying an existing assumption; append an update and touch only the affected note/question.
   - `major`: earnings beat/miss, guidance change, leadership/governance shift, target/rating change, or ICFR/audit development; update model, dossier, signals, conflicts, and synthesis.
4. **Recalculate numbers & refresh charts cleanly:**
   - Update `<company>-financial-model-*.xlsx` (save a dated update script in `data/`), run LibreOffice recalc, and regenerate affected charts via `make_charts.py` if chart numbers moved.
   - Preserve provenance: mark every core number `Verified` (10-K/10-Q/8-K/12b-25), `Estimate` (consensus/street), `Assumption`, or `Derived`. Never launder an earlier estimate into a verified fact.
5. **Audit & conflict discipline on `major` changes:**
   - Before flipping rating/target or calling a risk resolved, run an independent read-only sanity/devil's-advocate check on claims and calculations.
   - Keep unresolved tensions visible in `company.json -> active_conflicts` (constructive view, counter view, resolution trigger) rather than averaging them into vague prose.
6. **Write incremental updates:**
   - **Append** a new dated Markdown file in `updates/YYYY-MM-DD-<slug>.md` with `date`, `title`, `type` (`Earnings | Model Update | News | Valuation | Note`), `impact` (`major | minor | no_change`), `summary`, `rating_after`, `price_target_after`, and `revised_sections`. Never edit/delete older update files except to fix typos.
   - **Selectively revise** only affected `dossier/` files, bumping their `updated_at` and setting a concise `revision_note` in frontmatter so Alpha flags what changed.
   - **Update `synthesis.md` & `company.json`** (`updated_at`, `rating`, `rating_note`, `price_target`, `prior_price_target`, `reference_price`, `reference_date`, `upside`, `market_cap`, `signals`, `assumptions`, `active_conflicts`, `open_questions`).
7. **Validate privacy + schema, preview, and publish:**
   ```bash
   .venv/bin/python -m alpha.scripts.push_company <staging-dir> --dry-run
   # Local preview:
   .venv/bin/python -m alpha.scripts.push_company <staging-dir>
   PORT=5004 .venv/bin/python -m alpha.app
   # Live VM publish (when deploying):
   .venv/bin/python -m alpha.scripts.push_company <staging-dir> --deploy --replace
   ```
8. **Post-publish check:** Verify `/alpha/<ticker>`, the new update permalink, any revised `#section` anchors, chart rendering, and zero leaked local paths or personal data.

---

## Installing Locally

Run from the root of your local `alpha` checkout:

```bash
ln -sfn "$PWD/skills/alpha-research" ~/.claude/skills/alpha-research
ln -sfn "$PWD/skills/alpha-research" ~/.agents/skills/alpha-research
```
