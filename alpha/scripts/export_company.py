"""Export a company from an Alpha SQLite database back to a validated Alpha folder.

Usage:
    python -m alpha.scripts.export_company <ticker> <out_dir> [--db PATH] [--media-dir PATH]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from alpha import config
from alpha.models import AlphaDatabase


def _table_sep(aligns: list[str], count: int) -> str:
    cols: list[str] = []
    for idx in range(count):
        a = aligns[idx] if idx < len(aligns) else 'left'
        if a == 'center':
            cols.append(':---:')
        elif a == 'right':
            cols.append('---:')
        else:
            cols.append('---')
    return '| ' + ' | '.join(cols) + ' |'


def blocks_to_markdown(blocks: list[dict[str, Any]]) -> str:
    """Serialize structured Alpha blocks back to Markdown."""
    chunks: list[str] = []
    for block in blocks or []:
        btype = block.get('type')
        if btype == 'h':
            level = max(2, min(4, int(block.get('level') or 3)))
            chunks.append(('#' * level) + ' ' + str(block.get('text') or ''))
        elif btype == 'p':
            chunks.append(str(block.get('text') or ''))
        elif btype == 'quote':
            chunks.append('> ' + str(block.get('text') or ''))
        elif btype == 'hr':
            chunks.append('---')
        elif btype in ('ul', 'ol'):
            lines: list[str] = []
            for idx, item in enumerate(block.get('items') or [], start=1):
                prefix = f'{idx}. ' if btype == 'ol' else '- '
                if isinstance(item, dict):
                    lines.append(prefix + str(item.get('text') or ''))
                    indent = ' ' * len(prefix)
                    for sub in item.get('sub') or []:
                        lines.append(f'{indent}- {sub}')
                else:
                    lines.append(prefix + str(item))
            chunks.append('\n'.join(lines))
        elif btype == 'table':
            header = [str(c) for c in (block.get('header') or [])]
            aligns = list(block.get('align') or ['left'] * len(header))
            rows = block.get('rows') or []
            lines = [
                '| ' + ' | '.join(header) + ' |',
                _table_sep(aligns, len(header)),
            ]
            for row in rows:
                cells = [str(c) for c in row]
                lines.append('| ' + ' | '.join(cells) + ' |')
            chunks.append('\n'.join(lines))
        elif btype == 'image':
            cap = str(block.get('caption') or '')
            src = str(block.get('src') or '')
            chunks.append(f'![{cap}]({src})')
    return ('\n\n'.join(chunks) + '\n') if chunks else ''


def export_company(
    ticker: str,
    out_dir: Path,
    *,
    db_path: Path = config.DATABASE_PATH,
    media_dir: Path | None = None,
) -> dict[str, Any]:
    """Export one company from AlphaDatabase into an authoring folder."""
    db_path = Path(db_path)
    if not db_path.is_file():
        raise ValueError(f'Alpha database not found: {db_path}')

    db = AlphaDatabase(db_path, media_dir=media_dir)
    company = db.get_company(ticker)
    if not company:
        raise ValueError(f'Company {ticker!r} not found in {db_path}')

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    meta = {
        'format': 1,
        'ticker': company['ticker'],
        'display_ticker': company['display_ticker'],
        'exchange': company['exchange'],
        'name': company['name'],
        'sector': company['sector'],
        'rating': company['rating'],
        'rating_note': company['rating_note'],
        'price_target': company['price_target'],
        'prior_price_target': company['prior_price_target'],
        'reference_price': company['reference_price'],
        'reference_date': company['reference_date'],
        'upside': company['upside'],
        'market_cap': company['market_cap'],
        'valuation_method': company['valuation_method'],
        'valuation_range': company['valuation_range'],
        'thesis_one_liner': company['thesis_one_liner'],
        'initiated_at': company['initiated_at'],
        'updated_at': company['updated_at'],
        'scenarios': company['scenarios'],
        'signals': company['signals'],
        'assumptions': company['assumptions'],
        'active_conflicts': company['active_conflicts'],
        'open_questions': company['open_questions'],
    }
    (out_dir / 'company.json').write_text(
        json.dumps(meta, indent=2, ensure_ascii=False) + '\n',
        encoding='utf-8',
    )
    (out_dir / 'synthesis.md').write_text(
        blocks_to_markdown(company['synthesis_blocks']),
        encoding='utf-8',
    )

    sections = db.get_sections(company['id'])
    group_counts: dict[str, int] = {}
    for sec in sections:
        g_slug = sec['group_slug']
        g_dir = out_dir / 'dossier' / g_slug
        g_dir.mkdir(parents=True, exist_ok=True)
        group_file = g_dir / 'group.json'
        if not group_file.exists():
            group_file.write_text(
                json.dumps({'title': sec['group_title']}, ensure_ascii=False) + '\n',
                encoding='utf-8',
            )
        idx = group_counts.get(g_slug, 0)
        group_counts[g_slug] = idx + 1
        fm_lines = [
            '---',
            f'title: {json.dumps(sec["title"], ensure_ascii=False)}',
            f'slug: {json.dumps(sec["slug"])}',
            f'updated_at: {json.dumps(sec["updated_at"])}',
        ]
        if sec.get('revision_note'):
            fm_lines.append(f'revision_note: {json.dumps(sec["revision_note"], ensure_ascii=False)}')
        fm_lines.extend(['---', ''])
        body = blocks_to_markdown(sec['blocks'])
        (g_dir / f'{idx:02d}-{sec["slug"]}.md').write_text(
            '\n'.join(fm_lines) + body,
            encoding='utf-8',
        )

    updates = db.get_updates(company['id'])
    updates_dir = out_dir / 'updates'
    updates_dir.mkdir(parents=True, exist_ok=True)
    for upd in updates:
        revised = ', '.join(upd.get('revised_sections') or [])
        fm_lines = [
            '---',
            f'date: {json.dumps(upd["published_date"])}',
            f'title: {json.dumps(upd["title"], ensure_ascii=False)}',
            f'slug: {json.dumps(upd["slug"])}',
            f'type: {json.dumps(upd["update_type"])}',
            f'impact: {json.dumps(upd["impact"])}',
            f'summary: {json.dumps(upd["summary"], ensure_ascii=False)}',
            f'rating_after: {json.dumps(upd["rating_after"])}',
            f'price_target_after: {json.dumps(upd["price_target_after"])}',
            f'revised_sections: [{revised}]',
            '---',
            '',
        ]
        body = blocks_to_markdown(upd['blocks'])
        (updates_dir / f'{upd["slug"]}.md').write_text(
            '\n'.join(fm_lines) + body,
            encoding='utf-8',
        )

    images = db.get_images_map(company['id'])
    charts_dir = out_dir / 'charts'
    charts_dir.mkdir(parents=True, exist_ok=True)
    for name, info in images.items():
        data = db.media.get(info['storage_key'])
        if data is None:
            raise RuntimeError(f'Missing chart media {name!r} ({info["storage_key"]})')
        (charts_dir / name).write_bytes(data)

    return {
        'ticker': company['ticker'],
        'sections': len(sections),
        'updates': len(updates),
        'charts': len(images),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description='Export an Alpha company from SQLite to a folder.')
    parser.add_argument('ticker')
    parser.add_argument('out_dir', type=Path)
    parser.add_argument('--db', type=Path, default=config.DATABASE_PATH)
    parser.add_argument('--media-dir', type=Path)
    args = parser.parse_args(argv)
    try:
        summary = export_company(
            args.ticker,
            args.out_dir,
            db_path=args.db,
            media_dir=args.media_dir,
        )
    except ValueError as exc:
        print(f'Error: {exc}', file=sys.stderr)
        return 1
    print(
        f'Exported {summary["ticker"]}: {summary["sections"]} sections, '
        f'{summary["updates"]} updates, {summary["charts"]} charts -> {args.out_dir}'
    )
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
