"""Validate an Alpha company folder and import it into a local or live database.

Usage: python -m alpha.scripts.push_company <folder> [--dry-run | --deploy [--replace] | --db PATH] [--config PATH]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from alpha import config
from alpha.format import block_text, load_company, validate_company, word_count
from alpha.models import AlphaDatabase
from alpha.scripts.push_remote import DEFAULT_CONFIG, DeployError, load_settings, push_remote


def _print_summary(company: dict) -> None:
    meta = company['meta']
    sections = company['sections']
    updates = company['updates']
    charts: set[str] = set()
    words = sum(word_count(block_text(b)) for b in company['synthesis_blocks'])
    for item in [*sections, *updates]:
        for b in item['blocks']:
            words += word_count(block_text(b))
            if b.get('type') == 'image' and b.get('src'):
                charts.add(str(b['src']))
    print(f'Ticker: {meta.get("display_ticker") or str(meta["ticker"]).upper()} ({meta["ticker"]})')
    print(f'Name: {meta["name"]}')
    print(f'Rating: {meta.get("rating") or "—"} | Target: {meta.get("price_target") or "—"}')
    print(f'Updates: {len(updates)}')
    print(f'Sections: {len(sections)}')
    print(f'Charts: {len(charts)}')
    print(f'Words: {words}')


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description='Validate and import an Alpha company dossier.')
    parser.add_argument('folder', type=Path)
    parser.add_argument('--dry-run', action='store_true', help='validate and summarize without writing to the DB')
    parser.add_argument('--db', type=Path, help='local content database path (not with --deploy)')
    parser.add_argument('--deploy', action='store_true', help='import directly into the live VM DB')
    parser.add_argument('--replace', action='store_true', help='with --deploy, replace an existing live ticker')
    parser.add_argument('--config', type=Path, default=DEFAULT_CONFIG, help='deploy settings file (with --deploy)')
    args = parser.parse_args(argv)

    if args.deploy and (args.dry_run or args.db):
        parser.error('--deploy cannot be combined with --dry-run or --db')
    if args.replace and not args.deploy:
        parser.error('--replace needs --deploy')

    company = load_company(args.folder)
    errors = validate_company(company, args.folder)
    if errors:
        print('Invalid company:')
        for err in errors:
            print(f'  {err}')
        return 1

    _print_summary(company)
    if args.dry_run:
        return 0

    ticker = str(company['meta']['ticker']).lower()
    if args.deploy:
        try:
            settings = load_settings(args.config)
            cid = push_remote(args.folder, ticker, settings, replace=args.replace)
        except DeployError as exc:
            print(f'Deploy failed: {exc}', file=sys.stderr)
            return 1
        print(f'Imported {ticker} as company {cid} on the VM')
        site = settings.get('ALPHA_SITE_URL', '').rstrip('/')
        if site:
            print(f'Deployed: {site}/{ticker}')
        return 0

    cid = AlphaDatabase(args.db or config.DATABASE_PATH).import_company(args.folder)
    print(f'Imported {ticker} as company {cid}')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
