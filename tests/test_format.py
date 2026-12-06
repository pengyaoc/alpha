import json
from pathlib import Path

import pytest
from PIL import Image

from alpha.format import (
    block_text,
    load_company,
    parse_frontmatter,
    parse_markdown,
    slugify,
    validate_company,
    word_count,
)


def _write_png(path: Path, size=(200, 120)):
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new('RGB', size, (240, 240, 240)).save(path, 'PNG')


def _make_sample_company(root: Path) -> Path:
    co = root / 'nvda'
    (co / 'dossier' / '01-company-research').mkdir(parents=True)
    (co / 'updates').mkdir(parents=True)
    _write_png(co / 'charts' / 'fig1.png')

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


def test_parse_frontmatter_handles_scalars_quotes_and_lists():
    text = (
        '---\n'
        'title: "Q3: Results & Outlook"\n'
        'date: 2026-11-18\n'
        'revised_sections: [overview, valuation-summary]\n'
        'tags:\n'
        '  - earnings\n'
        '  - ceo\n'
        '---\n\n'
        'Body paragraph.\n'
    )
    meta, body = parse_frontmatter(text)
    assert meta['title'] == 'Q3: Results & Outlook'
    assert meta['date'] == '2026-11-18'
    assert meta['revised_sections'] == ['overview', 'valuation-summary']
    assert meta['tags'] == ['earnings', 'ceo']
    assert body.strip() == 'Body paragraph.'


def test_parse_markdown_covers_headings_lists_quotes_tables_images_and_hr():
    md = (
        '### Cost of Capital\n\n'
        '> Quote line one\n'
        '> quote line two.\n\n'
        '1. First item\n'
        '   - Nested bullet A\n'
        '   - Nested bullet B\n'
        '2. Second item\n\n'
        '- Simple bullet\n\n'
        '---\n\n'
        '| Company | P/E | Notes |\n'
        '|:---|---:|:---|\n'
        '| NVDA | 9.6x | 2008* |\n'
        '| AMD | | |\n\n'
        '![Figure 1: Comps](charts/fig1.png)\n'
    )
    blocks = parse_markdown(md)
    types = [b['type'] for b in blocks]
    assert types == ['h', 'quote', 'ol', 'ul', 'hr', 'table', 'image']
    assert blocks[0] == {'type': 'h', 'level': 3, 'text': 'Cost of Capital'}
    assert blocks[1]['text'] == 'Quote line one quote line two.'
    assert blocks[2]['items'][0] == {'text': 'First item', 'sub': ['Nested bullet A', 'Nested bullet B']}
    assert blocks[2]['items'][1] == 'Second item'
    assert blocks[5]['align'] == ['left', 'right', 'left']
    assert blocks[5]['rows'][1] == ['AMD', '', '']
    assert blocks[6] == {'type': 'image', 'src': 'charts/fig1.png', 'caption': 'Figure 1: Comps'}
    assert 'NVDA' in block_text(blocks[5])
    assert word_count('Hello world 123') == 3
    assert slugify('1. Executive Summary & PT!') == '1-executive-summary-pt'


def test_load_and_validate_company_happy_path(tmp_path):
    co = _make_sample_company(tmp_path)
    company = load_company(co)
    errors = validate_company(company, co)
    assert errors == []
    assert company['meta']['ticker'] == 'nvda'
    assert len(company['sections']) == 1
    assert company['sections'][0]['group_title'] == 'Company Research'
    assert len(company['updates']) == 1
    assert company['updates'][0]['impact'] == 'major'


def test_validate_company_catches_invalid_ticker_dates_and_missing_chart(tmp_path):
    co = _make_sample_company(tmp_path)
    meta_path = co / 'company.json'
    meta = json.loads(meta_path.read_text())
    meta['ticker'] = 'NVDA/BAD'
    meta['updated_at'] = 'not-a-date'
    meta['rating'] = 'STRONG_BUY'
    meta_path.write_text(json.dumps(meta))
    (co / 'charts' / 'fig1.png').unlink()

    company = load_company(co)
    errors = validate_company(company, co)
    joined = '\n'.join(errors)
    assert 'ticker' in joined
    assert 'updated_at' in joined
    assert 'rating' in joined
    assert 'charts/fig1.png' in joined


@pytest.mark.parametrize(
    'leak',
    [
        '/Users/alice/Documents/secret.md',
        'See 02-areas/finance/equity-research/nvda.md',
        'personal_vault/notes',
        'Contact me at foo@gmail.com',
        'file:///tmp/model.xlsx',
    ],
)
def test_validate_company_rejects_personal_data_and_local_paths(tmp_path, leak):
    co = _make_sample_company(tmp_path)
    sec = co / 'dossier' / '01-company-research' / '01-company-overview.md'
    sec.write_text(sec.read_text() + f'\n{leak}\n', encoding='utf-8')
    company = load_company(co)
    errors = validate_company(company, co)
    assert any('personal' in e.lower() or 'private' in e.lower() for e in errors)


def test_validate_company_allows_normal_corporate_prose_and_filings(tmp_path):
    co = _make_sample_company(tmp_path)
    sec = co / 'dossier' / '01-company-research' / '01-company-overview.md'
    sec.write_text(
        sec.read_text()
        + '\nLong-term upside vs. peer group. Source: [10-K](https://www.sec.gov/Archives/edgar/data/1045810/10k.htm). Investor relations: ir@nvidia.com.\n',
        encoding='utf-8',
    )
    company = load_company(co)
    assert validate_company(company, co) == []
