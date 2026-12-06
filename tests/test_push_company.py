import ast
from pathlib import Path
from types import SimpleNamespace

import pytest

from alpha.models import AlphaDatabase
from alpha.scripts import push_company, push_remote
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


def test_push_remote_uses_dot_venv_and_checks_db_as_service_user(tmp_path):
    co = _make_sample_company(tmp_path)
    commands: list[list[str]] = []

    def fake_run(cmd, capture_output=True, text=True):
        commands.append(cmd)
        cmd_str = ' '.join(cmd)
        if 'scp' in cmd[:4]:
            return SimpleNamespace(returncode=0, stdout='', stderr='')
        if 'test -f' in cmd_str:
            return SimpleNamespace(returncode=1, stdout='', stderr='')
        if 'sha256sum' in cmd_str:
            tar_arg = next(
                c[3] for c in commands if len(c) > 3 and c[2] == 'scp'
            )
            import hashlib

            digest = hashlib.sha256(Path(tar_arg).read_bytes()).hexdigest()
            return SimpleNamespace(returncode=0, stdout=f'{digest}  alpha-company.tar.gz\n', stderr='')
        if 'mktemp -d' in cmd_str:
            return SimpleNamespace(returncode=0, stdout='/tmp/alpha-stage-123\n', stderr='')
        if 'push_company' in cmd_str:
            return SimpleNamespace(returncode=0, stdout='Imported nvda as company 1\n', stderr='')
        if 'curl' in cmd_str:
            return SimpleNamespace(returncode=0, stdout='200', stderr='')
        return SimpleNamespace(returncode=0, stdout='', stderr='')

    settings = {
        'ALPHA_VM_INSTANCE': 'example-vm',
        'ALPHA_VM_ZONE': 'us-west1-a',
        'ALPHA_VM_PROJECT': 'example-proj',
        'ALPHA_VM_ACCOUNT': 'ops@example.com',
        'ALPHA_VM_SERVICE_USER': 'alpha',
        'ALPHA_VM_REMOTE_DB': '/opt/alpha/data/alpha.db',
        'ALPHA_VM_PORT': '5004',
    }
    cid = push_remote.push_remote(co, 'nvda', settings, run=fake_run)
    assert cid == 1

    ssh_cmds = [c[4] for c in commands if len(c) > 4 and c[2] == 'ssh']
    assert any('sudo -u alpha test -f /opt/alpha/data/alpha.db' in c for c in ssh_cmds)
    assert any('/opt/alpha/.venv/bin/python -m alpha.scripts.push_company' in c for c in ssh_cmds)
