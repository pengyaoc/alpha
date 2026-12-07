import json

import pytest

from alpha.format import (
    block_text,
    load_company,
    parse_frontmatter,
    parse_markdown,
    slugify,
    validate_company,
    word_count,
)
from tests.helpers import make_sample_company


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
    co = make_sample_company(tmp_path)
    company = load_company(co)
    errors = validate_company(company, co)
    assert errors == []
    assert company['meta']['ticker'] == 'nvda'
    assert len(company['sections']) == 1
    assert company['sections'][0]['group_title'] == 'Company Research'
    assert len(company['updates']) == 1
    assert company['updates'][0]['impact'] == 'major'


def test_validate_company_catches_invalid_ticker_dates_and_missing_chart(tmp_path):
    co = make_sample_company(tmp_path)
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
    co = make_sample_company(tmp_path)
    sec = co / 'dossier' / '01-company-research' / '01-company-overview.md'
    sec.write_text(sec.read_text() + f'\n{leak}\n', encoding='utf-8')
    company = load_company(co)
    errors = validate_company(company, co)
    assert any('personal' in e.lower() or 'private' in e.lower() for e in errors)


def test_validate_company_allows_normal_corporate_prose_and_filings(tmp_path):
    co = make_sample_company(tmp_path)
    sec = co / 'dossier' / '01-company-research' / '01-company-overview.md'
    sec.write_text(
        sec.read_text()
        + '\nLong-term upside vs. peer group. Source: [10-K](https://www.sec.gov/Archives/edgar/data/1045810/10k.htm). Investor relations: ir@nvidia.com.\n',
        encoding='utf-8',
    )
    company = load_company(co)
    assert validate_company(company, co) == []


def test_validate_rejects_nested_or_non_chart_image_paths(tmp_path):
    co = make_sample_company(tmp_path)
    sec = next((co / 'dossier').rglob('*.md'))
    sec.write_text(sec.read_text(encoding='utf-8') + '\n![x](charts/sub/fig.png)\n\n![y](img/fig.png)\n', encoding='utf-8')
    errors = validate_company(load_company(co), co)
    assert sum('must be "charts/<file>"' in e for e in errors) == 2
