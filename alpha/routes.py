"""Public Alpha equity research routes."""
from __future__ import annotations

import xml.etree.ElementTree as ET

from flask import Blueprint, Response, abort, current_app, jsonify, redirect, render_template, request, url_for

bp = Blueprint('alpha', __name__)

HOME_UPDATE_LIMIT = 6
HOME_WATCHLIST_LIMIT = 5


def _db():
    return current_app.config['CONTENT_DB']


def _load_company_or_404(ticker: str):
    db = _db()
    company = db.get_company(ticker)
    if not company:
        abort(404)
    return db, company


def _chart_url_fn(ticker: str):
    def _url(filename: str) -> str:
        return url_for('alpha.company_chart', ticker=ticker, filename=filename)
    return _url


def _group_sections(sections: list[dict]) -> list[dict]:
    groups: list[dict] = []
    by_key: dict[str, dict] = {}
    for sec in sections:
        key = sec['group_slug']
        if key not in by_key:
            grp = {'slug': key, 'title': sec['group_title'], 'sections': []}
            by_key[key] = grp
            groups.append(grp)
        by_key[key]['sections'].append(sec)
    return groups


def _build_company_context(db, company: dict, active_tab: str) -> dict:
    updates = db.get_updates(company['id'])
    sections = db.get_sections(company['id'])
    images_map = db.get_images_map(company['id'])
    section_titles = {s['slug']: s['title'] for s in sections}
    return {
        'company': company,
        'watchlist': db.list_companies(),
        'updates': updates,
        'sections': sections,
        'groups': _group_sections(sections),
        'chart_count': len(images_map),
        'images_map': images_map,
        'section_titles': section_titles,
        'chart_url_fn': _chart_url_fn(company['ticker']),
        'active_tab': active_tab,
    }


@bp.get('/')
def home():
    db = _db()
    companies = db.list_companies()
    recent_updates = db.list_recent_updates(limit=HOME_UPDATE_LIMIT)
    return render_template(
        'home.html',
        companies=companies,
        recent_updates=recent_updates,
        watchlist_limit=HOME_WATCHLIST_LIMIT,
    )


@bp.get('/watchlist')
def watchlist():
    return render_template('watchlist.html', companies=_db().list_companies())


@bp.get('/updates')
def updates():
    db = _db()
    companies = db.list_companies()
    recent_updates = db.list_recent_updates(limit=50)
    section_titles = db.get_all_section_titles()
    return render_template(
        'updates.html',
        companies=companies,
        recent_updates=recent_updates,
        section_titles=section_titles,
    )


@bp.get('/health')
def health():
    companies = _db().list_companies()
    resp = jsonify({'status': 'ok', 'companies': len(companies)})
    resp.headers['Cache-Control'] = 'no-store'
    return resp


@bp.get('/feed.xml')
def atom_feed():
    db = _db()
    recent = db.list_recent_updates(limit=25)
    ns = 'http://www.w3.org/2005/Atom'
    ET.register_namespace('', ns)
    feed = ET.Element(f'{{{ns}}}feed')
    ET.SubElement(feed, f'{{{ns}}}title').text = 'Alpha — Equity Research Updates'
    ET.SubElement(feed, f'{{{ns}}}subtitle').text = (
        'Personal research notes only — not financial, investment, tax, or legal advice.'
    )
    ET.SubElement(feed, f'{{{ns}}}id').text = url_for('alpha.atom_feed', _external=True)
    link_self = ET.SubElement(feed, f'{{{ns}}}link')
    link_self.set('href', url_for('alpha.atom_feed', _external=True))
    link_self.set('rel', 'self')
    link_alt = ET.SubElement(feed, f'{{{ns}}}link')
    link_alt.set('href', url_for('alpha.home', _external=True))
    link_alt.set('rel', 'alternate')

    updated_val = recent[0]['published_date'] + 'T00:00:00Z' if recent else '2026-01-01T00:00:00Z'
    ET.SubElement(feed, f'{{{ns}}}updated').text = updated_val

    for item in recent:
        entry = ET.SubElement(feed, f'{{{ns}}}entry')
        entry_url = url_for(
            'alpha.update_detail',
            ticker=item['ticker'],
            update_slug=item['slug'],
            _external=True,
        )
        ET.SubElement(entry, f'{{{ns}}}id').text = entry_url
        ET.SubElement(entry, f'{{{ns}}}title').text = (
            f'[{item["display_ticker"]}] {item["title"]}'
        )
        link = ET.SubElement(entry, f'{{{ns}}}link')
        link.set('href', entry_url)
        link.set('rel', 'alternate')
        ET.SubElement(entry, f'{{{ns}}}updated').text = f'{item["published_date"]}T00:00:00Z'
        if item.get('summary'):
            ET.SubElement(entry, f'{{{ns}}}summary').text = item['summary']

    xml_bytes = b'<?xml version="1.0" encoding="utf-8"?>\n' + ET.tostring(feed, encoding='utf-8')
    return Response(xml_bytes, mimetype='application/atom+xml')


@bp.get('/<ticker>')
def company_overview(ticker: str):
    if ticker != ticker.lower():
        return redirect(url_for('alpha.company_overview', ticker=ticker.lower()), code=302)
    db, company = _load_company_or_404(ticker)
    ctx = _build_company_context(db, company, active_tab='overview')
    return render_template('company_overview.html', **ctx)


@bp.get('/<ticker>/updates')
def company_updates(ticker: str):
    if ticker != ticker.lower():
        return redirect(url_for('alpha.company_updates', ticker=ticker.lower()), code=302)
    db, company = _load_company_or_404(ticker)
    ctx = _build_company_context(db, company, active_tab='updates')
    return render_template('company_updates.html', **ctx)


@bp.get('/<ticker>/updates/<update_slug>')
def update_detail(ticker: str, update_slug: str):
    if ticker != ticker.lower():
        return redirect(
            url_for('alpha.update_detail', ticker=ticker.lower(), update_slug=update_slug),
            code=302,
        )
    db, company = _load_company_or_404(ticker)
    ctx = _build_company_context(db, company, active_tab='updates')
    updates = ctx['updates']
    match_idx = next((idx for idx, u in enumerate(updates) if u['slug'] == update_slug), None)
    if match_idx is None:
        abort(404)
    ctx['update'] = updates[match_idx]
    ctx['newer_update'] = updates[match_idx - 1] if match_idx > 0 else None
    ctx['older_update'] = updates[match_idx + 1] if match_idx + 1 < len(updates) else None
    return render_template('update_detail.html', **ctx)


@bp.get('/<ticker>/dossier')
def company_dossier(ticker: str):
    if ticker != ticker.lower():
        return redirect(url_for('alpha.company_dossier', ticker=ticker.lower()), code=302)
    db, company = _load_company_or_404(ticker)
    ctx = _build_company_context(db, company, active_tab='dossier')
    return render_template('company_dossier.html', **ctx)


@bp.get('/<ticker>/charts/<path:filename>')
def company_chart(ticker: str, filename: str):
    if '/' in filename or '..' in filename:
        abort(404)
    db, company = _load_company_or_404(ticker)
    img = db.get_image(company['id'], filename)
    if not img:
        abort(404)
    etag = f'"{img["storage_key"]}"'
    inm = (request.headers.get('If-None-Match') or '').strip()
    if inm.startswith('W/'):
        inm = inm[2:].strip()
    is_versioned = request.args.get('v') == img['storage_key'][:12]
    cache_control = 'public, max-age=31536000, immutable' if is_versioned else 'public, max-age=300'
    if inm == etag:
        return Response(status=304, headers={'ETag': etag, 'Cache-Control': cache_control})
    payload = db.media.get(img['storage_key'])
    if payload is None:
        abort(404)
    return Response(
        payload,
        mimetype=img['mime'],
        headers={'ETag': etag, 'Cache-Control': cache_control},
    )
