"""Alpha SQLite content database and content-addressed media integration."""
from __future__ import annotations

import hashlib
import json
import sqlite3
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from PIL import Image

from alpha import config
from alpha.format import block_text, chart_name, iter_blocks, load_company, validate_company, word_count
from alpha.media import MediaStore

_MIME_BY_EXT = {'.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg'}

# company.json scalar fields stored verbatim as display strings (prices, dates, ratings).
COMPANY_TEXT_FIELDS = (
    'display_ticker', 'exchange', 'name', 'sector', 'rating', 'rating_note',
    'price_target', 'prior_price_target', 'reference_price', 'reference_date', 'upside',
    'market_cap', 'valuation_method', 'valuation_range', 'thesis_one_liner',
    'initiated_at', 'updated_at',
)
# company.json list fields stored as JSON text.
COMPANY_LIST_FIELDS = ('scenarios', 'signals', 'assumptions', 'active_conflicts', 'open_questions')

_JSON_COLUMNS = {
    'companies': ('synthesis_blocks', *COMPANY_LIST_FIELDS),
    'updates': ('revised_sections', 'blocks'),
    'sections': ('blocks',),
}

_SCHEMA = (
    '''CREATE TABLE IF NOT EXISTS companies (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ticker TEXT UNIQUE NOT NULL,
        display_ticker TEXT NOT NULL,
        exchange TEXT NOT NULL DEFAULT '',
        name TEXT NOT NULL,
        sector TEXT NOT NULL DEFAULT '',
        rating TEXT NOT NULL DEFAULT '',
        rating_note TEXT NOT NULL DEFAULT '',
        price_target TEXT NOT NULL DEFAULT '',
        prior_price_target TEXT NOT NULL DEFAULT '',
        reference_price TEXT NOT NULL DEFAULT '',
        reference_date TEXT NOT NULL DEFAULT '',
        upside TEXT NOT NULL DEFAULT '',
        market_cap TEXT NOT NULL DEFAULT '',
        valuation_method TEXT NOT NULL DEFAULT '',
        valuation_range TEXT NOT NULL DEFAULT '',
        thesis_one_liner TEXT NOT NULL,
        synthesis_blocks TEXT NOT NULL DEFAULT '[]',
        scenarios TEXT NOT NULL DEFAULT '[]',
        signals TEXT NOT NULL DEFAULT '[]',
        assumptions TEXT NOT NULL DEFAULT '[]',
        active_conflicts TEXT NOT NULL DEFAULT '[]',
        open_questions TEXT NOT NULL DEFAULT '[]',
        initiated_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        imported_at TEXT NOT NULL,
        content_checksum TEXT NOT NULL
    )''',
    '''CREATE TABLE IF NOT EXISTS updates (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        company_id INTEGER NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
        slug TEXT NOT NULL,
        published_date TEXT NOT NULL,
        title TEXT NOT NULL,
        update_type TEXT NOT NULL DEFAULT 'Note',
        impact TEXT NOT NULL DEFAULT 'minor',
        summary TEXT NOT NULL DEFAULT '',
        rating_after TEXT NOT NULL DEFAULT '',
        price_target_after TEXT NOT NULL DEFAULT '',
        revised_sections TEXT NOT NULL DEFAULT '[]',
        blocks TEXT NOT NULL,
        word_count INTEGER NOT NULL DEFAULT 0,
        UNIQUE(company_id, slug)
    )''',
    '''CREATE TABLE IF NOT EXISTS sections (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        company_id INTEGER NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
        ordinal INTEGER NOT NULL,
        group_slug TEXT NOT NULL,
        group_title TEXT NOT NULL,
        slug TEXT NOT NULL,
        title TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        revision_note TEXT NOT NULL DEFAULT '',
        blocks TEXT NOT NULL,
        word_count INTEGER NOT NULL DEFAULT 0,
        UNIQUE(company_id, slug),
        UNIQUE(company_id, ordinal)
    )''',
    '''CREATE TABLE IF NOT EXISTS images (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        company_id INTEGER NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
        name TEXT NOT NULL,
        mime TEXT NOT NULL,
        width INTEGER NOT NULL DEFAULT 0,
        height INTEGER NOT NULL DEFAULT 0,
        storage_key TEXT NOT NULL,
        UNIQUE(company_id, name)
    )''',
    # Matches the feed ordering (newest first, slug as tie-breaker). Per-company lookups
    # are served by the UNIQUE(company_id, ...) indexes.
    'CREATE INDEX IF NOT EXISTS idx_updates_published ON updates(published_date DESC, slug DESC)',
    # Superseded: idx_updates_date did not match the ORDER BY; idx_sections_ord duplicated
    # the UNIQUE(company_id, ordinal) index.
    'DROP INDEX IF EXISTS idx_updates_date',
    'DROP INDEX IF EXISTS idx_sections_ord',
)

_COMPANY_SELECT = '''
    SELECT c.*,
        (SELECT COUNT(*) FROM updates u WHERE u.company_id = c.id) AS update_count,
        (SELECT COUNT(*) FROM sections s WHERE s.company_id = c.id) AS section_count
    FROM companies c
'''


def _decode(row: sqlite3.Row | None, table: str) -> dict[str, Any] | None:
    if row is None:
        return None
    data = dict(row)
    for field in _JSON_COLUMNS[table]:
        if field in data:
            data[field] = json.loads(data[field] or '[]')
    return data


def _to_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False)


_KNOWN_TABLES = frozenset({'companies', 'updates', 'sections', 'images'})


def _insert(conn: sqlite3.Connection, table: str, row: dict[str, Any]) -> None:
    assert table in _KNOWN_TABLES
    cols = ', '.join(row)
    marks = ', '.join('?' * len(row))
    conn.execute(f'INSERT INTO {table} ({cols}) VALUES ({marks})', tuple(row.values()))


def _blocks_word_count(blocks: list[dict[str, Any]]) -> int:
    return sum(word_count(block_text(block)) for block in blocks)


def content_checksum(company: dict[str, Any], images: list[tuple[str, str]]) -> str:
    """Stable hash of a company's published content (ignores raw text and file paths)."""

    def public(entries):
        return [{k: v for k, v in e.items() if k not in ('raw_text', 'source_file')} for e in entries]

    payload = {
        'meta': company['meta'],
        'synthesis_blocks': company['synthesis_blocks'],
        'sections': public(company['sections']),
        'updates': public(company['updates']),
        'images': [list(pair) for pair in images],
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode('utf-8')).hexdigest()


class AlphaDatabase:
    """Content database for Alpha equity research companies, updates, sections, and charts."""

    def __init__(self, db_path: Path = config.DATABASE_PATH, media_dir: Path | None = None):
        self.db_path = Path(db_path)
        self.media = MediaStore(media_dir if media_dir is not None else config.media_dir_for(self.db_path))
        self.init_db()

    def get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=30)
        conn.row_factory = sqlite3.Row
        conn.execute('PRAGMA foreign_keys = ON')
        return conn

    def _all(self, sql: str, params: tuple = ()) -> list[sqlite3.Row]:
        with closing(self.get_connection()) as conn:
            return conn.execute(sql, params).fetchall()

    def _one(self, sql: str, params: tuple = ()) -> sqlite3.Row | None:
        with closing(self.get_connection()) as conn:
            return conn.execute(sql, params).fetchone()

    def init_db(self) -> None:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self.get_connection()) as conn:
            conn.execute('PRAGMA journal_mode = WAL')
            with conn:
                conn.execute('BEGIN IMMEDIATE')
                for statement in _SCHEMA:
                    conn.execute(statement)

    def import_company(self, folder: Path) -> int:
        """Validate a company folder, install its chart assets, and upsert it atomically."""
        folder = Path(folder)
        company = load_company(folder)
        errors = validate_company(company, folder)
        if errors:
            raise ValueError('Invalid company folder:\n' + '\n'.join(f'- {e}' for e in errors))

        # Persist referenced chart files before opening the SQLite write transaction so the
        # database never references media that is not on disk.
        names = sorted({chart_name(b.get('src', '')) for _, b in iter_blocks(company) if b.get('type') == 'image'})
        images: list[dict[str, Any]] = []
        for name in names:
            path = folder / 'charts' / name
            with Image.open(path) as im:
                width, height = im.size
            images.append({
                'name': name,
                'mime': _MIME_BY_EXT[path.suffix.lower()],
                'width': width,
                'height': height,
                'storage_key': self.media.put(path.read_bytes()),
            })

        meta = company['meta']
        ticker = str(meta['ticker']).lower()
        row: dict[str, Any] = {'ticker': ticker}
        row.update({field: str(meta.get(field) or '') for field in COMPANY_TEXT_FIELDS})
        row['display_ticker'] = row['display_ticker'] or ticker.upper()
        row['rating'] = row['rating'].upper()
        row['synthesis_blocks'] = _to_json(company['synthesis_blocks'])
        row.update({field: _to_json(meta.get(field) or []) for field in COMPANY_LIST_FIELDS})
        row['imported_at'] = datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ')
        row['content_checksum'] = content_checksum(company, [(i['name'], i['storage_key']) for i in images])

        cols = ', '.join(row)
        marks = ', '.join('?' * len(row))
        assignments = ', '.join(f'{c} = excluded.{c}' for c in row if c != 'ticker')
        with closing(self.get_connection()) as conn, conn:
            conn.execute('BEGIN IMMEDIATE')
            # Upsert keeps the company id stable across re-imports (permalinks, foreign keys).
            conn.execute(
                f'INSERT INTO companies ({cols}) VALUES ({marks}) ON CONFLICT(ticker) DO UPDATE SET {assignments}',
                tuple(row.values()),
            )
            company_id = int(conn.execute('SELECT id FROM companies WHERE ticker = ?', (ticker,)).fetchone()[0])
            for table in ('updates', 'sections', 'images'):
                conn.execute(f'DELETE FROM {table} WHERE company_id = ?', (company_id,))

            for sec in company['sections']:
                _insert(conn, 'sections', {
                    'company_id': company_id,
                    **{k: sec[k] for k in ('ordinal', 'group_slug', 'group_title', 'slug', 'title',
                                           'updated_at', 'revision_note')},
                    'blocks': _to_json(sec['blocks']),
                    'word_count': _blocks_word_count(sec['blocks']),
                })
            for upd in company['updates']:
                _insert(conn, 'updates', {
                    'company_id': company_id,
                    **{k: upd[k] for k in ('slug', 'published_date', 'title', 'update_type', 'impact',
                                           'summary', 'rating_after', 'price_target_after')},
                    'revised_sections': _to_json(upd['revised_sections']),
                    'blocks': _to_json(upd['blocks']),
                    'word_count': _blocks_word_count(upd['blocks']),
                })
            for image in images:
                _insert(conn, 'images', {'company_id': company_id, **image})

        return company_id

    def list_companies(self) -> list[dict[str, Any]]:
        rows = self._all(f'{_COMPANY_SELECT} ORDER BY c.updated_at DESC, c.display_ticker ASC')
        return [_decode(r, 'companies') for r in rows]

    def get_company(self, ticker: str) -> dict[str, Any] | None:
        return _decode(self._one(f'{_COMPANY_SELECT} WHERE c.ticker = ?', ((ticker or '').strip().lower(),)), 'companies')

    def list_recent_updates(self, limit: int = 20) -> list[dict[str, Any]]:
        """Newest updates across all companies, without their (large) body blocks."""
        rows = self._all(
            '''SELECT u.id, u.company_id, u.slug, u.published_date, u.title, u.update_type, u.impact,
                u.summary, u.rating_after, u.price_target_after, u.revised_sections, u.word_count,
                c.ticker, c.display_ticker, c.name AS company_name
            FROM updates u
            JOIN companies c ON c.id = u.company_id
            ORDER BY u.published_date DESC, u.slug DESC, c.ticker
            LIMIT ?''',
            (int(limit),),
        )
        return [_decode(r, 'updates') for r in rows]

    def get_section_titles(self) -> dict[int, dict[str, str]]:
        """Section titles for every company: {company_id: {section slug: title}}."""
        titles: dict[int, dict[str, str]] = {}
        for r in self._all('SELECT company_id, slug, title FROM sections'):
            titles.setdefault(int(r['company_id']), {})[r['slug']] = r['title']
        return titles

    def get_updates(self, company_id: int) -> list[dict[str, Any]]:
        rows = self._all(
            'SELECT * FROM updates WHERE company_id = ? ORDER BY published_date DESC, slug DESC',
            (int(company_id),),
        )
        return [_decode(r, 'updates') for r in rows]

    def get_sections(self, company_id: int) -> list[dict[str, Any]]:
        rows = self._all('SELECT * FROM sections WHERE company_id = ? ORDER BY ordinal', (int(company_id),))
        return [_decode(r, 'sections') for r in rows]

    def get_images_map(self, company_id: int) -> dict[str, dict[str, Any]]:
        rows = self._all(
            'SELECT name, mime, width, height, storage_key FROM images WHERE company_id = ?',
            (int(company_id),),
        )
        return {r['name']: dict(r) for r in rows}

    def get_image(self, company_id: int, name: str) -> dict[str, Any] | None:
        row = self._one(
            'SELECT name, mime, width, height, storage_key FROM images WHERE company_id = ? AND name = ?',
            (int(company_id), name),
        )
        return dict(row) if row else None

    def check_integrity(self) -> None:
        with closing(self.get_connection()) as conn:
            qc = [tuple(r) for r in conn.execute('PRAGMA quick_check').fetchall()]
            if qc != [('ok',)]:
                raise ValueError(f'SQLite quick_check failed: {qc}')
            fk = [tuple(r) for r in conn.execute('PRAGMA foreign_key_check').fetchall()]
            if fk:
                raise ValueError(f'SQLite foreign_key_check failed: {fk}')
