
import pytest

from alpha.format import load_company, validate_company
from alpha.models import AlphaDatabase
from alpha.scripts import export_company
from tests.test_format import _make_sample_company


def test_export_company_round_trips_to_valid_alpha_folder(tmp_path):
    src_dir = _make_sample_company(tmp_path / 'src')
    # Add nested list + blockquote + subheading to test richer round-trip fidelity
    sec = src_dir / 'dossier' / '01-company-research' / '01-company-overview.md'
    sec.write_text(
        sec.read_text(encoding='utf-8')
        + '\n### Key Drivers\n\n> Quoted thesis check.\n\n1. Compute demand\n   - Rubin rack ramp\n2. Networking share\n',
        encoding='utf-8',
    )

    db1_path = tmp_path / 'db1.db'
    db1 = AlphaDatabase(db1_path)
    db1.import_company(src_dir)
    orig = db1.get_company('nvda')

    exported_dir = tmp_path / 'exported-nvda'
    rc = export_company.main(['nvda', str(exported_dir), '--db', str(db1_path)])
    assert rc == 0

    loaded = load_company(exported_dir)
    assert validate_company(loaded, exported_dir) == []
    assert (exported_dir / 'charts' / 'fig1.png').is_file()

    db2 = AlphaDatabase(tmp_path / 'db2.db')
    cid2 = db2.import_company(exported_dir)
    reimported = db2.get_company('nvda')
    assert reimported['content_checksum'] == orig['content_checksum']
    assert reimported['update_count'] == orig['update_count']
    assert reimported['section_count'] == orig['section_count']
    assert db2.get_image(cid2, 'fig1.png')['storage_key'] == db1.get_image(orig['id'], 'fig1.png')['storage_key']


def test_export_company_unknown_ticker_fails_cleanly(tmp_path):
    db_path = tmp_path / 'empty.db'
    AlphaDatabase(db_path)
    with pytest.raises(ValueError):
        export_company.export_company('unknown', tmp_path / 'out', db_path=db_path)
    assert export_company.main(['unknown', str(tmp_path / 'out2'), '--db', str(db_path)]) == 1
