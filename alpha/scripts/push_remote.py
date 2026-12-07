"""Import one validated Alpha company folder straight into the live VM database."""
from __future__ import annotations

import hashlib
import shlex
import subprocess
import tarfile
import tempfile
from pathlib import Path

from alpha import config

DEFAULT_CONFIG = config.BASE_DIR / 'deploy' / 'deploy.local.env'
REQUIRED_KEYS = (
    'ALPHA_VM_INSTANCE',
    'ALPHA_VM_ZONE',
    'ALPHA_VM_PROJECT',
    'ALPHA_VM_ACCOUNT',
    'ALPHA_VM_SERVICE_USER',
    'ALPHA_VM_REMOTE_DB',
    'ALPHA_VM_PORT',
)
REMOTE_COMPANY_UPLOAD = 'alpha-company.tar.gz'


class DeployError(Exception):
    pass


def load_settings(path: Path) -> dict[str, str]:
    if not path.is_file():
        raise DeployError(f'deploy config not found: {path} (copy deploy/deploy.local.env.example)')
    settings: dict[str, str] = {}
    for line in path.read_text(encoding='utf-8').splitlines():
        line = line.strip()
        if line and not line.startswith('#') and '=' in line:
            key, _, value = line.partition('=')
            settings[key.strip()] = value.strip()
    return settings


def _gcloud_flags(settings: dict[str, str]) -> list[str]:
    flags = [
        f'--zone={settings["ALPHA_VM_ZONE"]}',
        f'--project={settings["ALPHA_VM_PROJECT"]}',
        f'--account={settings["ALPHA_VM_ACCOUNT"]}',
    ]
    if settings.get('ALPHA_VM_IAP', '').lower() in ('1', 'true', 'yes'):
        flags.append('--tunnel-through-iap')
    return flags


def _vm_target(settings: dict[str, str]) -> str:
    user = settings.get('ALPHA_VM_SSH_USER')
    return f'{user}@{settings["ALPHA_VM_INSTANCE"]}' if user else settings['ALPHA_VM_INSTANCE']


def _gcloud(settings: dict[str, str], run, verb: str, *args: str, what: str, check: bool = True):
    """Run `gcloud compute <verb>`; return stdout, or the raw result when check=False."""
    result = run(['gcloud', 'compute', verb, *args, *_gcloud_flags(settings)], capture_output=True, text=True)
    if not check:
        return result
    if result.returncode != 0:
        raise DeployError(f'{what} failed: {(result.stderr or result.stdout or "").strip()}')
    return result.stdout or ''


def _ssh(settings: dict[str, str], run, command: str, what: str) -> str:
    return _gcloud(settings, run, 'ssh', _vm_target(settings), f'--command={command}', what=what)


def _upload(settings: dict[str, str], run, local: Path, remote: str, what: str) -> None:
    digest = hashlib.sha256(local.read_bytes()).hexdigest()
    _gcloud(settings, run, 'scp', str(local), f'{_vm_target(settings)}:{remote}', what=what)
    _ssh(settings, run, f'chmod 600 ~/{remote}', f'{what} permissions')
    if _ssh(settings, run, f'sha256sum ~/{remote}', f'{what} hash').split()[:1] != [digest]:
        raise DeployError(f'{what}: SHA256 mismatch after upload; live site unchanged')


def push_remote(folder: Path, ticker: str, settings: dict[str, str], replace: bool = False, run=subprocess.run) -> int:
    missing = [key for key in REQUIRED_KEYS if not settings.get(key)]
    if missing:
        raise DeployError(f'missing deploy setting(s): {", ".join(missing)}')

    svc = shlex.quote(settings['ALPHA_VM_SERVICE_USER'])
    remote_db = settings['ALPHA_VM_REMOTE_DB']
    repo_root = Path(settings.get('ALPHA_VM_REPO_ROOT') or Path(remote_db).parent.parent)
    remote_media = settings.get('ALPHA_VM_MEDIA_DIR') or str(config.default_media_dir(remote_db))
    python = shlex.quote(settings.get('ALPHA_VM_PYTHON') or str(repo_root / '.venv/bin/python'))
    pythonpath = f'PYTHONPATH={shlex.quote(str(repo_root))}'
    media_helper = f'sudo env {pythonpath} {python} -m alpha.scripts.media_transfer'
    importer = (
        f'sudo -u {svc} env {pythonpath} ALPHA_MEDIA_DIR={shlex.quote(remote_media)} '
        f'{python} -m alpha.scripts.push_company'
    )

    def ssh(cmd: str, what: str) -> str:
        return _ssh(settings, run, cmd, what)

    exists_cmd = f'sudo -u {svc} test -f {shlex.quote(remote_db)}'
    exists = _gcloud(settings, run, 'ssh', _vm_target(settings), f'--command={exists_cmd}', what='', check=False)
    if exists.returncode == 0:
        check_live = (
            f'sudo -u {svc} {python} -c '
            + shlex.quote(
                f'import sqlite3; c=sqlite3.connect({remote_db!r}); '
                f'print(1 if c.execute("SELECT 1 FROM companies WHERE ticker=?", ({ticker!r},)).fetchone() else 0)'
            )
        )
        if ssh(check_live, 'checking live ticker').strip() == '1' and not replace:
            raise DeployError(f'{ticker} is already live; pass --replace to update it')
        ssh(f'{media_helper} backup --db {shlex.quote(remote_db)} --owner {svc}', 'snapshot of live database')

    with tempfile.TemporaryDirectory(prefix='alpha-upload-') as temporary:
        archive = Path(temporary) / REMOTE_COMPANY_UPLOAD
        with tarfile.open(archive, 'w:gz') as tar:
            tar.add(folder, arcname='company')
        _upload(settings, run, archive, REMOTE_COMPANY_UPLOAD, 'company upload')

    stage = ssh(
        f'stage=$(sudo -u {svc} mktemp -d) && sudo tar -xzf ~/{REMOTE_COMPANY_UPLOAD} -C "$stage" '
        f'--no-same-owner && sudo chown -R {svc}: "$stage" && echo "$stage"',
        'unpacking company',
    ).strip()
    try:
        out = ssh(f'{importer} {shlex.quote(stage)}/company --db {shlex.quote(remote_db)}', 'import on VM')
    finally:
        ssh(f'sudo rm -rf {shlex.quote(stage)} ~/{REMOTE_COMPANY_UPLOAD}', 'staging cleanup')

    cid = None
    for line in out.splitlines():
        if line.startswith('Imported '):
            cid = int(line.rsplit(' ', 1)[-1])
    if cid is None:
        raise DeployError(f'import on VM printed no company id: {out.strip()[-300:]}')

    integrity_cmd = (
        f'sudo -u {svc} env {pythonpath} {python} -c '
        + shlex.quote(
            f'from alpha.models import AlphaDatabase; db=AlphaDatabase({remote_db!r}, {remote_media!r}); '
            f'db.check_integrity(); assert db.get_company({ticker!r}) is not None'
        )
    )
    ssh(integrity_cmd, 'live integrity check')

    port = settings['ALPHA_VM_PORT']
    health_code = ssh(f"curl -s -o /dev/null -w '%{{http_code}}' http://127.0.0.1:{port}/health", 'health check').strip()
    page_code = ssh(f"curl -s -o /dev/null -w '%{{http_code}}' http://127.0.0.1:{port}/{shlex.quote(ticker)}", 'ticker check').strip()
    if health_code != '200' or page_code != '200':
        raise DeployError(f'expected HTTP 200 on health ({health_code}) and /{ticker} ({page_code})')
    return cid
