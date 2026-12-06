# Incremental Update Playbook

## 1. Impact Triage Rubric

| Trigger | Impact | Required Edits |
|---|---|---|
| Routine commentary, confirms consensus range, no KPI or thesis delta | `no_change` | Usually verbal only; skip publishing unless explicitly requested |
| Single data point, filing confirmation, question answered | `minor` | Append `updates/YYYY-MM-DD-*.md`; optionally update `open_questions` / `signals` |
| Earnings release, guidance shift, CEO/governance event, target/rating change | `major` | Append update + revise `synthesis.md`, affected `dossier/` sections (`updated_at` + `revision_note`), `company.json` snapshot, signals, assumptions, and conflicts |

## 2. Provenance Statuses

Use consistent statuses in `assumptions` and model tables:
- **Verified**: Primary SEC filing (`10-K`, `10-Q`, `8-K`, `NT 10-Q` / `12b-25`, proxy) fetched from EDGAR (`data.sec.gov/submissions/CIK<10-digit>.json`), official company release, or direct market close (`query1.finance.yahoo.com/v8/finance/chart/<TICKER>`).
- **Estimate**: Street consensus, third-party tracker, or broker source.
- **Assumption**: Analyst judgment input (WACC, target multiple, terminal growth, scenario weights).
- **Derived**: Calculated model output driven by Excel formulas (`DCF!`, `Scenarios!`).

## 3. Staging Export & Refresh Cycle

1. Export the stored company state into a clean scratch staging folder before editing:
   ```bash
   .venv/bin/python -m alpha.scripts.export_company <ticker> <staging-dir>
   ```
2. Verify recent SEC filings via `data.sec.gov/submissions/CIK<10-digit>.json` (note `nt 10-q` / `8-k` exhibits) and latest closing share price / market cap before touching assumptions.

## 4. Devil's-Advocate & Sanity Gate (Before `major` Publish)

1. Confirm Excel model formulas were recalculated with LibreOffice (`/opt/homebrew/bin/soffice --headless --convert-to xlsx` or existing model script) — or document explicit valuation bridge arithmetic when primary model tables await an upcoming filing — and ensure scenario values match `company.json`.
2. Verify any contradiction (e.g., beat-and-raise vs. governance or ICFR risk) is explicitly captured in `active_conflicts` with a concrete `resolution_trigger`.
3. Check whether any `open_questions` became `resolved` and cite the exact filing/source.
4. Run `.venv/bin/python -m alpha.scripts.push_company <folder> --dry-run` and ensure 0 errors and 0 leaked local paths.
5. For visual sanity on changed tables or newly generated charts, import locally (`push_company <folder>`) and preview on port `5004` before running `--deploy --replace`.
