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
from alpha.format import block_text, load_company, validate_company, word_count
from alpha.media import MediaStore

_MIME_BY_EXT = {'.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg'}
_COMPANY_JSON_FIELDS = (
    'synthesis_blocks',
    'scenarios',
    'signals',
    'assumptions',
    'active_conflicts',
    'open_questions',
)


_COMPANY_SELECT = '''
    SELECT c.*,
        (SELECT COUNT(*) FROM updates u WHERE u.company_id = c.id) AS update_count,
        (SELECT COUNT(*) FROM sections s WHERE s.company_id = c.id) AS section_count,
        (SELECT COALESCE(SUM(s.word_count), 0) FROM sections s WHERE s.company_id = c.id) AS section_words,
        (SELECT COUNT(*) FROM images i WHERE i.company_id = c.id) AS image_count,
        (
            SELECT u.title FROM updates u
            WHERE u.company_id = c.id ORDER BY u.published_date DESC, u.slug DESC LIMIT 1
        ) AS latest_update_title,
        (
            SELECT u.slug FROM updates u
            WHERE u.company_id = c.id ORDER BY u.published_date DESC, u.slug DESC LIMIT 1
        ) AS latest_update_slug,
        (
            SELECT u.published_date FROM updates u
            WHERE u.company_id = c.id ORDER BY u.published_date DESC, u.slug DESC LIMIT 1
        ) AS latest_update_date
    FROM companies c
'''


def _blocks_word_count(blocks: list[dict[str, Any]]) -> int:
    return sum(word_count(block_text(block)) for block in blocks)


def _decode_company_row(row: sqlite3.Row) -> dict[str, Any]:
    data = dict(row)
    for field in _COMPANY_JSON_FIELDS:
        data[field] = json.loads(data.get(field) or '[]')
    return data


def _decode_update_row(row: sqlite3.Row) -> dict[str, Any]:
    data = dict(row)
    data['revised_sections'] = json.loads(data.get('revised_sections') or '[]')
    data['blocks'] = json.loads(data.get('blocks') or '[]')
    return data


def _decode_section_row(row: sqlite3.Row) -> dict[str, Any]:
    data = dict(row)
    data['blocks'] = json.loads(data.get('blocks') or '[]')
    return data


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

    def init_db(self) -> None:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self.get_connection()) as conn:
            conn.execute('PRAGMA journal_mode = WAL')
            with conn:
                conn.execute('BEGIN IMMEDIATE')
                conn.execute('''
                    CREATE TABLE IF NOT EXISTS companies (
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
                    )
                ''')
                conn.execute('''
                    CREATE TABLE IF NOT EXISTS updates (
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
                    )
                ''')
                conn.execute('''
                    CREATE TABLE IF NOT EXISTS sections (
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
                    )
                ''')
                conn.execute('''
                    CREATE TABLE IF NOT EXISTS images (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        company_id INTEGER NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
                        name TEXT NOT NULL,
                        mime TEXT NOT NULL,
                        width INTEGER NOT NULL DEFAULT 0,
                        height INTEGER NOT NULL DEFAULT 0,
                        storage_key TEXT NOT NULL,
                        UNIQUE(company_id, name)
                    )
                ''')
                conn.execute('CREATE INDEX IF NOT EXISTS idx_updates_date ON updates(published_date DESC, id DESC)')
                conn.execute('CREATE INDEX IF NOT EXISTS idx_sections_ord ON sections(company_id, ordinal)')

    def import_company(self, folder: Path) -> int:
        """Validate a company folder, install its chart assets, and upsert atomically."""
        folder = Path(folder)
        company = load_company(folder)
        errors = validate_company(company, folder)
        if errors:
            raise ValueError('Invalid company folder:\n' + '\n'.join(f'- {e}' for e in errors))

        meta = company['meta']
        sections = company['sections']
        updates = company['updates']

        # Gather and persist referenced chart images before opening the SQLite write tx.
        chart_names: set[str] = set()
        for block in company['synthesis_blocks']:
            if block.get('type') == 'image' and str(block.get('src', '')).startswith('charts/'):
                chart_names.add(block['src'][len('charts/'):])
        for container in (sections, updates):
            for entry in container:
                for block in entry['blocks']:
                    if block.get('type') == 'image' and str(block.get('src', '')).startswith('charts/'):
                        chart_names.add(block['src'][len('charts/'):])

        stored_images: list[tuple[str, str, int, int, str]] = []
        for name in sorted(chart_names):
            img_path = folder / 'charts' / name
            data = img_path.read_bytes()
            with Image.open(img_path) as im:
                width, height = im.size
            mime = _MIME_BY_EXT[img_path.suffix.lower()]
            key = self.media.put(data)
            stored_images.append((name, mime, width, height, key))

        checksum_payload = {
            'meta': meta,
            'synthesis_blocks': company['synthesis_blocks'],
            'sections': [
                {k: v for k, v in s.items() if k not in ('raw_text', 'source_file')}
                for s in sections
            ],
            'updates': [
                {k: v for k, v in u.items() if k not in ('raw_text', 'source_file')}
                for u in updates
            ],
            'images': [[name, key] for name, _, _, _, key in stored_images],
        }
        checksum = hashlib.sha256(
            json.dumps(checksum_payload, sort_keys=True, ensure_ascii=False).encode('utf-8')
        ).hexdigest()

        now_iso = datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ')
        ticker = str(meta['ticker']).lower()

        with closing(self.get_connection()) as conn, conn:
            conn.execute('BEGIN IMMEDIATE')
            existing = conn.execute('SELECT id FROM companies WHERE ticker = ?', (ticker,)).fetchone()
            params = (
                ticker,
                str(meta.get('display_ticker') or ticker.upper()),
                str(meta.get('exchange') or ''),
                str(meta['name']),
                str(meta.get('sector') or ''),
                str(meta.get('rating') or '').upper(),
                str(meta.get('rating_note') or ''),
                str(meta.get('price_target') or ''),
                str(meta.get('prior_price_target') or ''),
                str(meta.get('reference_price') or ''),
                str(meta.get('reference_date') or ''),
                str(meta.get('upside') or ''),
                str(meta.get('market_cap') or ''),
                str(meta.get('valuation_method') or ''),
                str(meta.get('valuation_range') or ''),
                str(meta['thesis_one_liner']),
                json.dumps(company['synthesis_blocks'], ensure_ascii=False),
                json.dumps(meta.get('scenarios') or [], ensure_ascii=False),
                json.dumps(meta.get('signals') or [], ensure_ascii=False),
                json.dumps(meta.get('assumptions') or [], ensure_ascii=False),
                json.dumps(meta.get('active_conflicts') or [], ensure_ascii=False),
                json.dumps(meta.get('open_questions') or [], ensure_ascii=False),
                str(meta['initiated_at']),
                str(meta['updated_at']),
                now_iso,
                checksum,
            )
            if existing:
                company_id = int(existing['id'])
                conn.execute(
                    '''UPDATE companies SET
                        ticker=?, display_ticker=?, exchange=?, name=?, sector=?,
                        rating=?, rating_note=?, price_target=?, prior_price_target=?,
                        reference_price=?, reference_date=?, upside=?, market_cap=?,
                        valuation_method=?, valuation_range=?, thesis_one_liner=?,
                        synthesis_blocks=?, scenarios=?, signals=?, assumptions=?,
                        active_conflicts=?, open_questions=?, initiated_at=?, updated_at=?,
                        imported_at=?, content_checksum=?
                    WHERE id=?''',
                    (*params, company_id),
                )
                conn.execute('DELETE FROM updates WHERE company_id = ?', (company_id,))
                conn.execute('DELETE FROM sections WHERE company_id = ?', (company_id,))
                conn.execute('DELETE FROM images WHERE company_id = ?', (company_id,))
            else:
                cur = conn.execute(
                    '''INSERT INTO companies (
                        ticker, display_ticker, exchange, name, sector,
                        rating, rating_note, price_target, prior_price_target,
                        reference_price, reference_date, upside, market_cap,
                        valuation_method, valuation_range, thesis_one_liner,
                        synthesis_blocks, scenarios, signals, assumptions,
                        active_conflicts, open_questions, initiated_at, updated_at,
                        imported_at, content_checksum
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)''',
                    params,
                )
                company_id = int(cur.lastrowid)

            for sec in sections:
                conn.execute(
                    '''INSERT INTO sections (
                        company_id, ordinal, group_slug, group_title, slug, title,
                        updated_at, revision_note, blocks, word_count
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)''',
                    (
                        company_id,
                        int(sec['ordinal']),
                        sec['group_slug'],
                        sec['group_title'],
                        sec['slug'],
                        sec['title'],
                        sec['updated_at'],
                        sec['revision_note'],
                        json.dumps(sec['blocks'], ensure_ascii=False),
                        _blocks_word_count(sec['blocks']),
                    ),
                )

            for upd in updates:
                conn.execute(
                    '''INSERT INTO updates (
                        company_id, slug, published_date, title, update_type, impact,
                        summary, rating_after, price_target_after, revised_sections,
                        blocks, word_count
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)''',
                    (
                        company_id,
                        upd['slug'],
                        upd['published_date'],
                        upd['title'],
                        upd['update_type'],
                        upd['impact'],
                        upd['summary'],
                        upd['rating_after'],
                        upd['price_target_after'],
                        json.dumps(upd['revised_sections'], ensure_ascii=False),
                        json.dumps(upd['blocks'], ensure_ascii=False),
                        _blocks_word_count(upd['blocks']),
                    ),
                )

            for name, mime, width, height, key in stored_images:
                conn.execute(
                    '''INSERT INTO images (company_id, name, mime, width, height, storage_key)
                    VALUES (?, ?, ?, ?, ?, ?)''',
                    (company_id, name, mime, width, height, key),
                )

        return company_id

    def list_companies(self) -> list[dict[str, Any]]:
        with closing(self.get_connection()) as conn:
            rows = conn.execute(
                f'{_COMPANY_SELECT} ORDER BY c.updated_at DESC, c.display_ticker ASC'
            ).fetchall()
        return [_decode_company_row(r) for r in rows]

    def list_recent_updates(self, limit: int = 20) -> list[dict[str, Any]]:
        with closing(self.get_connection()) as conn:
            rows = conn.execute(
                '''SELECT u.*, c.ticker, c.display_ticker, c.name AS company_name
                FROM updates u
                JOIN companies c ON c.id = u.company_id
                ORDER BY u.published_date DESC, u.slug DESC
                LIMIT ?''',
                (int(limit),),
            ).fetchall()
        return [_decode_update_row(r) for r in rows]

    def get_all_section_titles(self) -> dict[tuple[int, str], str]:
        with closing(self.get_connection()) as conn:
            rows = conn.execute('SELECT company_id, slug, title FROM sections').fetchall()
        return {(int(r['company_id']), r['slug']): r['title'] for r in rows}

    def get_company(self, ticker: str) -> dict[str, Any] | None:
        slug = (ticker or '').strip().lower()
        with closing(self.get_connection()) as conn:
            row = conn.execute(
                f'{_COMPANY_SELECT} WHERE c.ticker = ?',
                (slug,),
            ).fetchone()
        return _decode_company_row(row) if row else None

    def get_updates(self, company_id: int) -> list[dict[str, Any]]:
        with closing(self.get_connection()) as conn:
            rows = conn.execute(
                '''SELECT * FROM updates WHERE company_id = ?
                ORDER BY published_date DESC, slug DESC''',
                (int(company_id),),
            ).fetchall()
        return [_decode_update_row(r) for r in rows]

    def get_update(self, company_id: int, slug: str) -> dict[str, Any] | None:
        with closing(self.get_connection()) as conn:
            row = conn.execute(
                'SELECT * FROM updates WHERE company_id = ? AND slug = ?',
                (int(company_id), slug),
            ).fetchone()
        return _decode_update_row(row) if row else None

    def get_sections(self, company_id: int) -> list[dict[str, Any]]:
        with closing(self.get_connection()) as conn:
            rows = conn.execute(
                'SELECT * FROM sections WHERE company_id = ? ORDER BY ordinal ASC',
                (int(company_id),),
            ).fetchall()
        return [_decode_section_row(r) for r in rows]

    def get_images_map(self, company_id: int) -> dict[str, dict[str, Any]]:
        with closing(self.get_connection()) as conn:
            rows = conn.execute(
                'SELECT name, mime, width, height, storage_key FROM images WHERE company_id = ?',
                (int(company_id),),
            ).fetchall()
        return {
            r['name']: {
                'mime': r['mime'],
                'width': r['width'],
                'height': r['height'],
                'storage_key': r['storage_key'],
            }
            for r in rows
        }

    def get_image(self, company_id: int, name: str) -> dict[str, Any] | None:
        with closing(self.get_connection()) as conn:
            row = conn.execute(
                'SELECT name, mime, width, height, storage_key FROM images WHERE company_id = ? AND name = ?',
                (int(company_id), name),
            ).fetchone()
        return dict(row) if row else None

    def check_integrity(self) -> None:
        with closing(self.get_connection()) as conn:
            qc = [tuple(r) for r in conn.execute('PRAGMA quick_check').fetchall()]
            if qc != [('ok',)]:
                raise ValueError(f'SQLite quick_check failed: {qc}')
            fk = [tuple(r) for r in conn.execute('PRAGMA foreign_key_check').fetchall()]
            if fk:
                raise ValueError(f'SQLite foreign_key_check failed: {fk}')
