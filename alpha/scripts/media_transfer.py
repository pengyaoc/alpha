"""Metadata backup, media object verification, and pruning for Alpha."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import pwd
import re
import sqlite3
import tarfile
import tempfile
import time
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

from alpha import config
from alpha.media import MediaStore


def media_keys(db_path: Path) -> list[str]:
    with closing(sqlite3.connect(f'file:{Path(db_path)}?mode=ro', uri=True)) as db:
        cols = {row[1] for row in db.execute('PRAGMA table_info(images)')}
        if 'storage_key' not in cols:
            return []
        return sorted({row[0] for row in db.execute('SELECT storage_key FROM images')})


def list_keys(media_dir: Path) -> list[str]:
    root = Path(media_dir)
    if not root.is_dir():
        return []
    return sorted(p.name for p in root.glob('??/*') if re.fullmatch(r'[0-9a-f]{64}', p.name))


def _owner(path: Path, owner: str | None) -> None:
    if owner:
        account = pwd.getpwnam(owner)
        os.chown(path, account.pw_uid, account.pw_gid)


def backup_metadata(db_path: Path, owner: str | None = None, name: str | None = None) -> Path:
    db_path = Path(db_path)
    if name is not None and not re.fullmatch(r'[a-z0-9][a-z0-9-]*', name):
        raise ValueError(f'Bad backup name: {name!r}')
    destination = db_path.parent / 'backups' / f'{name or db_path.stem + "-latest"}.tar.gz'
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.alpha-snapshot-', dir=destination.parent) as temporary:
        tmp = Path(temporary)
        snapshot = tmp / db_path.name
        with (
            closing(sqlite3.connect(f'file:{db_path}?mode=ro', uri=True)) as source,
            closing(sqlite3.connect(snapshot)) as target,
        ):
                source.backup(target)
                if [tuple(r) for r in target.execute('PRAGMA quick_check')] != [('ok',)]:
                    raise ValueError('Snapshot integrity check failed')
        snapshot.chmod(0o600)
        digest = hashlib.sha256(snapshot.read_bytes()).hexdigest()
        manifest = {
            'created_utc': datetime.now(UTC).isoformat(),
            'files': {db_path.name: {'sha256': digest, 'bytes': snapshot.stat().st_size}},
        }
        (tmp / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
        pending = tmp / 'snapshot.tar.gz'
        with tarfile.open(pending, 'w:gz') as tar:
            tar.add(snapshot, arcname=db_path.name, recursive=False)
            tar.add(tmp / 'manifest.json', arcname='manifest.json', recursive=False)
        pending.chmod(0o600)
        _owner(pending, owner)
        os.replace(pending, destination)
    return destination


def _backup_media_keys(db_path: Path) -> set[str]:
    archive = Path(db_path).parent / 'backups' / f'{Path(db_path).stem}-latest.tar.gz'
    if not archive.is_file():
        return set()
    with tempfile.TemporaryDirectory(prefix='.alpha-prune-', dir=archive.parent) as temporary:
        with tarfile.open(archive, 'r:gz') as tar:
            member = tar.getmember(Path(db_path).name)
            snapshot = Path(temporary) / Path(db_path).name
            with tar.extractfile(member) as source:
                snapshot.write_bytes(source.read())
        return set(media_keys(snapshot))


def prune_media(
    db_path: Path,
    media_dir: Path | None = None,
    grace_seconds: int = 24 * 3600,
    now: float | None = None,
) -> tuple[int, int]:
    store = MediaStore(media_dir if media_dir is not None else config.media_dir_for(db_path))
    keep = set(media_keys(db_path)) | _backup_media_keys(db_path)
    cutoff = (time.time() if now is None else now) - grace_seconds
    removed = freed = 0
    for key in list_keys(store.root):
        if key in keep:
            continue
        path = store.path(key)
        stat = path.stat()
        if stat.st_mtime > cutoff:
            continue
        path.unlink()
        removed += 1
        freed += stat.st_size
    return removed, freed


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    backup = commands.add_parser('backup')
    backup.add_argument('--db', type=Path, required=True)
    backup.add_argument('--owner')
    backup.add_argument('--name')
    prune = commands.add_parser('prune')
    prune.add_argument('--db', type=Path, required=True)
    prune.add_argument('--media-dir', type=Path)
    prune.add_argument('--grace-seconds', type=int, default=24 * 3600)
    args = parser.parse_args(argv)
    if args.command == 'backup':
        print('Verified metadata backup:', backup_metadata(args.db, args.owner, args.name))
    else:
        removed, freed = prune_media(args.db, args.media_dir, grace_seconds=args.grace_seconds)
        print(f'Pruned unused media objects: {removed} ({freed / 2**20:.1f} MB)')


if __name__ == '__main__':
    main()
