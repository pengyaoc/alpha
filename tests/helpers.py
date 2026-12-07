"""Shared test fixtures: a small but complete sample company folder."""
import json
from pathlib import Path

from PIL import Image


def write_png(path: Path, size=(200, 120)):
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new('RGB', size, (240, 240, 240)).save(path, 'PNG')


def make_sample_company(root: Path) -> Path:
    co = root / 'nvda'
    (co / 'dossier' / '01-company-research').mkdir(parents=True)
    (co / 'updates').mkdir(parents=True)
    write_png(co / 'charts' / 'fig1.png')

    meta = {
        'format': 1,
        'ticker': 'nvda',
        'display_ticker': 'NVDA',
        'exchange': 'NASDAQ',
        'name': 'NVIDIA Corporation',
        'sector': 'Semiconductors',
        'rating': 'BUY',
        'rating_note': 'Higher risk',
        'price_target': '$280',
        'prior_price_target': '$260',
        'reference_price': '$150.96',
        'reference_date': '2026-11-18',
        'upside': '+85.5%',
        'market_cap': '$3.65T',
        'valuation_method': '50% DCF / 30% P/E / 20% EV/EBITDA',
        'valuation_range': '$211 - $390',
        'scenarios': [
            {'label': 'Bull', 'value': '$409', 'weight': '20%', 'note': 'FY28E EPS $20.22'},
            {'label': 'Base', 'value': '$290', 'weight': '50%', 'note': 'FY28E EPS $17.72'},
            {'label': 'Bear', 'value': '$146', 'weight': '30%', 'note': 'FY28E EPS $12.74'},
        ],
        'thesis_one_liner': 'AI factory leader trading under 10x NTM EPS despite 75% FY28 outlook.',
        'initiated_at': '2026-10-31',
        'updated_at': '2026-11-18',
        'signals': [
            {
                'id': 'SIG-1',
                'signal': 'Permanent CEO appointment',
                'current_read': 'Colette Kress interim CEO',
                'why_it_matters': 'Multiple discount persists while search continues.',
                'falsifier': 'Prolonged search or weak external hire.',
            }
        ],
        'assumptions': [
            {
                'id': 'ASM-1',
                'assumption': 'FY2028 revenue growth',
                'value': '74.8%',
                'source_status': 'Derived',
                'sensitivity': '5 pts CAGR = ~$35/sh',
                'falsifier': 'Hyperscaler capex digestion.',
            }
        ],
        'active_conflicts': [
            {
                'title': 'CEO departure vs. accelerating demand',
                'bull_view': 'Q3 beat and 75% FY28 guide show customer demand unaffected.',
                'bear_view': 'Governance overhang and DOJ/China probes cap multiple.',
                'status': 'Active',
                'resolution_trigger': 'Permanent CEO naming and investigation findings.',
            }
        ],
        'open_questions': [
            {
                'id': 'Q1',
                'priority': 'P0',
                'question': 'Will Q3 10-Q disclose new Megaspeed probe details?',
                'status': 'open',
                'resolution': '',
                'source': '',
            }
        ],
    }
    (co / 'company.json').write_text(json.dumps(meta, indent=2), encoding='utf-8')
    (co / 'synthesis.md').write_text(
        'Q3 FY2027 beat consensus while the CEO transition keeps the multiple compressed.\n',
        encoding='utf-8',
    )
    (co / 'dossier' / '01-company-research' / '01-company-overview.md').write_text(
        '---\n'
        'title: "1. Company Overview"\n'
        'updated_at: "2026-11-18"\n'
        'revision_note: "Updated Q3 metrics"\n'
        '---\n\n'
        'NVIDIA designs AI factory racks.\n\n'
        '| Metric | FY2026 | H1 FY27 |\n'
        '|---|---|---|\n'
        '| Revenue ($B) | 215.9 | 177.8 |\n\n'
        '![Figure 1: Revenue Trajectory](charts/fig1.png)\n',
        encoding='utf-8',
    )
    (co / 'updates' / '2026-11-18-q3-results.md').write_text(
        '---\n'
        'date: "2026-11-18"\n'
        'title: "Q3 FY2027 results and CEO transition"\n'
        'type: "Earnings"\n'
        'impact: "major"\n'
        'summary: "Beat Q3 revenue ($115.8B) and raised PT to $280 despite CEO exit."\n'
        'rating_after: "BUY"\n'
        'price_target_after: "$280"\n'
        'revised_sections: [company-overview]\n'
        '---\n\n'
        'Revenue grew **103% YoY**.\n',
        encoding='utf-8',
    )
    return co
