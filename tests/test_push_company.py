import ast
from pathlib import Path

import pytest

from alpha.models import AlphaDatabase
from alpha.scripts import push_company
from tests.test_format import _make_sample_company


def test_push_company_dry_run_and_local_db(tmp_path, capsys):
    co = _make_sample_company(tmp_path)
    db_path = tmp_path / 'local.db'

    assert push_company.main([str(co), '--dry-run']) == 0
    out = capsys.readouterr().out
    assert 'Ticker: NVDA' in out
    assert 'Updates: 1' in out
    assert not db_path.exists()

    assert push_company.main([str(co), '--db', str(db_path)]) == 0
    assert db_path.exists()
    db = AlphaDatabase(db_path)
    assert db.get_company('nvda')['name'] == 'NVIDIA Corporation'


def test_push_company_invalid_folder_and_conflicting_flags(tmp_path, capsys):
    bad = tmp_path / 'bad'
    bad.mkdir()
    assert push_company.main([str(bad), '--dry-run']) == 1
    assert 'Invalid company' in capsys.readouterr().out

    with pytest.raises(SystemExit):
        push_company.main([str(bad), '--deploy', '--dry-run'])
    with pytest.raises(SystemExit):
        push_company.main([str(bad), '--replace'])


def test_vm_python_311_syntax_compatibility():
    """Target production runtime supports Python 3.11; fail if 3.12+ syntax sneaks into alpha."""
    root = Path(__file__).resolve().parents[1]
    targets = list((root / 'alpha').rglob('*.py'))
    for path in targets:
        ast.parse(path.read_text(encoding='utf-8'), filename=str(path), feature_version=(3, 11))
