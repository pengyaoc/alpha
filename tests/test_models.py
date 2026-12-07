import json

import pytest

from alpha.models import AlphaDatabase
from tests.helpers import make_sample_company, write_png


def test_import_company_stores_metadata_sections_updates_and_media(tmp_path):
    co_dir = make_sample_company(tmp_path)
    db = AlphaDatabase(tmp_path / 'alpha.db')

    cid = db.import_company(co_dir)
    assert cid > 0
    db.check_integrity()

    companies = db.list_companies()
    assert len(companies) == 1
    c = companies[0]
    assert c['ticker'] == 'nvda'
    assert c['display_ticker'] == 'NVDA'
    assert c['update_count'] == 1
    assert c['section_count'] == 1
    assert c['scenarios'][0]['label'] == 'Bull'

    sections = db.get_sections(cid)
    assert len(sections) == 1
    assert sections[0]['slug'] == 'company-overview'
    assert sections[0]['revision_note'] == 'Updated Q3 metrics'

    updates = db.get_updates(cid)
    assert len(updates) == 1
    assert updates[0]['slug'] == '2026-11-18-q3-results'
    assert updates[0]['revised_sections'] == ['company-overview']

    img = db.get_image(cid, 'fig1.png')
    assert img is not None
    assert img['width'] == 200
    assert img['height'] == 120
    assert img['mime'] == 'image/png'
    assert db.media.get(img['storage_key']) is not None


def test_reimport_updates_company_in_place_and_keeps_others_intact(tmp_path):
    nvda_dir = make_sample_company(tmp_path)
    tsla_dir = tmp_path / 'tsla'
    (tsla_dir / 'updates').mkdir(parents=True)
    write_png(tsla_dir / 'charts' / 't1.png', (300, 180))
    (tsla_dir / 'company.json').write_text(json.dumps({
        'format': 1,
        'ticker': 'tsla',
        'display_ticker': 'TSLA',
        'exchange': 'NASDAQ',
        'name': 'Tesla, Inc.',
        'sector': 'Automotive',
        'rating': 'SELL',
        'price_target': '$85',
        'thesis_one_liner': 'Priced beyond bull case.',
        'initiated_at': '2026-11-03',
        'updated_at': '2026-11-03',
    }), encoding='utf-8')
    (tsla_dir / 'updates' / '2026-11-03-initiation.md').write_text(
        '---\n'
        'date: "2026-11-03"\n'
        'title: "Initiating coverage"\n'
        'type: "Initiation"\n'
        'impact: "major"\n'
        '---\n\n'
        '![Figure 1](charts/t1.png)\n',
        encoding='utf-8',
    )

    db = AlphaDatabase(tmp_path / 'alpha.db')
    nvda_id = db.import_company(nvda_dir)
    tsla_id = db.import_company(tsla_dir)

    checksum_before = db.get_company('nvda')['content_checksum']
    assert db.import_company(nvda_dir) == nvda_id
    assert db.get_company('nvda')['content_checksum'] == checksum_before

    # Append a second update to NVDA and re-import
    (nvda_dir / 'updates' / '2026-12-06-rubin-rack-update.md').write_text(
        '---\n'
        'date: "2026-12-06"\n'
        'title: "Rubin shipment update"\n'
        'type: "News"\n'
        'impact: "minor"\n'
        'summary: "New rack milestones."\n'
        '---\n\n'
        'Rubin racks deployed cleanly.\n',
        encoding='utf-8',
    )
    meta = json.loads((nvda_dir / 'company.json').read_text())
    meta['updated_at'] = '2026-12-06'
    (nvda_dir / 'company.json').write_text(json.dumps(meta))

    assert db.import_company(nvda_dir) == nvda_id
    nvda_after = db.get_company('nvda')
    assert nvda_after['content_checksum'] != checksum_before
    updates = db.get_updates(nvda_id)
    assert [u['published_date'] for u in updates] == ['2026-12-06', '2026-11-18']

    # Recent updates across companies show NVDA newest first, TSLA untouched
    recent = db.list_recent_updates(limit=10)
    assert [r['published_date'] for r in recent] == ['2026-12-06', '2026-11-18', '2026-11-03']
    assert db.get_company('tsla')['id'] == tsla_id
    assert db.get_image(tsla_id, 't1.png')['width'] == 300


def test_import_invalid_company_raises_and_writes_nothing(tmp_path):
    db = AlphaDatabase(tmp_path / 'alpha.db')
    bad_dir = tmp_path / 'broken'
    bad_dir.mkdir()
    with pytest.raises(ValueError):
        db.import_company(bad_dir)
    assert db.list_companies() == []
    assert db.get_company('missing') is None


def test_init_db_drops_superseded_indexes(tmp_path):
    import sqlite3

    path = tmp_path / 'alpha.db'
    AlphaDatabase(path)
    with sqlite3.connect(path) as conn:
        conn.execute('CREATE INDEX idx_sections_ord ON sections(company_id, ordinal)')
    AlphaDatabase(path)
    with sqlite3.connect(path) as conn:
        names = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'index'")}
    assert 'idx_sections_ord' not in names
    assert 'idx_updates_published' in names
