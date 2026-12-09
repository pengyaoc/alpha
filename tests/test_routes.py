import xml.etree.ElementTree as ET

from alpha.app import create_app
from alpha.models import AlphaDatabase
from tests.helpers import make_sample_company


def _make_app(tmp_path, with_sample=True):
    db = AlphaDatabase(tmp_path / 'alpha.db')
    if with_sample:
        co = make_sample_company(tmp_path)
        db.import_company(co)
    app = create_app(content_db=db)
    app.config['TESTING'] = True
    return app, db


def test_empty_home_and_health_are_public(tmp_path):
    app, _ = _make_app(tmp_path, with_sample=False)
    client = app.test_client()

    home = client.get('/')
    assert home.status_code == 200
    assert b'Alpha' in home.data
    assert 'Set-Cookie' not in home.headers
    assert home.headers['Cache-Control'].startswith('public')
    assert home.headers['X-Content-Type-Options'] == 'nosniff'
    assert home.headers['Referrer-Policy'] == 'same-origin'

    health = client.get('/health')
    assert health.status_code == 200
    assert health.get_json() == {'status': 'ok', 'companies': 0}


def test_coverage_home_overview_updates_dossier_and_permalink(tmp_path):
    app, _db = _make_app(tmp_path)
    client = app.test_client()

    home = client.get('/')
    assert home.status_code == 200
    html = home.get_data(as_text=True)
    assert 'NVDA' in html
    assert 'NVIDIA Corporation' in html
    assert '$280' in html
    assert 'BUY' in html
    assert 'Q3 FY2027 results and CEO transition' in html
    assert 'Latest Updates' in html
    assert 'href="/watchlist"' in html
    # Home rows link once to the company; no repeated per-stock tab buttons
    assert 'card-action-btn' not in html
    assert 'Dossier ·' not in html

    # Top nav: Home + Watchlist + Updates; Atom stays in <head> and footer
    nav_segment = html.split('class="alpha-nav"', 1)[1].split('</nav>', 1)[0]
    assert 'Home' in nav_segment
    assert 'Watchlist' in nav_segment
    assert 'Updates' in nav_segment
    assert 'Latest' not in nav_segment
    assert 'Atom Feed' not in nav_segment

    watch = client.get('/watchlist')
    assert watch.status_code == 200
    watch_html = watch.get_data(as_text=True)
    assert 'data-watch-filter' in watch_html
    assert watch_html.count('class="watch-row"') == 1
    assert 'href="/nvda"' in watch_html
    assert 'aria-current="page">Watchlist' in watch_html

    assert client.get('/latest').status_code == 404
    latest = client.get('/updates')
    assert latest.status_code == 200
    latest_html = latest.get_data(as_text=True)
    assert '<h1>Updates</h1>' in latest_html
    assert 'Watched Stocks' not in latest_html
    assert 'class="watch-row"' not in latest_html
    assert 'Q3 FY2027 results and CEO transition' in latest_html
    assert 'data-ticker-filter="nvda"' in latest_html

    overview = client.get('/nvda')
    assert overview.status_code == 200
    ov_html = overview.get_data(as_text=True)
    assert 'Current Model' in ov_html
    assert 'Inside the Dossier' in ov_html
    assert 'Permanent CEO appointment' in ov_html
    assert 'FY2028 revenue growth' in ov_html
    assert 'CEO departure vs. accelerating demand' in ov_html
    assert 'Will Q3 10-Q disclose new Megaspeed probe details?' in ov_html
    assert 'data-company-subnav' in ov_html
    assert 'data-ticker-switcher' in ov_html
    assert 'Overview' in ov_html
    assert 'Updates' in ov_html
    assert 'Dossier' in ov_html

    updates = client.get('/nvda/updates')
    assert updates.status_code == 200
    up_html = updates.get_data(as_text=True)
    assert '2026-11-18' in up_html
    assert '/nvda/updates/2026-11-18-q3-results' in up_html
    assert 'class="company-hero"' not in up_html
    assert 'data-ticker-switcher' in up_html
    assert 'value="/nvda/updates"' in up_html

    detail = client.get('/nvda/updates/2026-11-18-q3-results')
    assert detail.status_code == 200
    det_html = detail.get_data(as_text=True)
    assert 'Revenue grew' in det_html
    assert '<strong>103% YoY</strong>' in det_html
    assert '/nvda/dossier#company-overview' in det_html
    assert 'data-company-subnav' in det_html

    dossier = client.get('/nvda/dossier')
    assert dossier.status_code == 200
    dos_html = dossier.get_data(as_text=True)
    assert 'id="company-overview"' in dos_html
    assert 'Updated 2026-11-18' in dos_html
    assert 'alpha-table' in dos_html
    assert 'alpha-chart-trigger' in dos_html
    assert '/nvda/charts/fig1.png?v=' in dos_html
    assert 'class="company-hero"' not in dos_html
    assert 'value="/nvda/dossier"' in dos_html

    assert client.get('/nvda/updates/missing').status_code == 404
    missing_co = client.get('/nonexistent')
    assert missing_co.status_code == 404
    assert b'Company not found' in missing_co.data


def test_chart_route_etag_conditional_and_cache_headers(tmp_path):
    app, db = _make_app(tmp_path)
    client = app.test_client()
    company = db.get_company('nvda')
    img = db.get_image(company['id'], 'fig1.png')
    ver = img['storage_key'][:12]

    unversioned = client.get('/nvda/charts/fig1.png')
    assert unversioned.status_code == 200
    assert unversioned.mimetype == 'image/png'
    assert unversioned.headers['Cache-Control'] == 'public, max-age=300'
    etag = unversioned.headers['ETag']

    versioned = client.get(f'/nvda/charts/fig1.png?v={ver}')
    assert versioned.status_code == 200
    assert versioned.headers['Cache-Control'] == 'public, max-age=31536000, immutable'

    not_modified = client.get(f'/nvda/charts/fig1.png?v={ver}', headers={'If-None-Match': etag})
    assert not_modified.status_code == 304

    assert client.get('/nvda/charts/missing.png').status_code == 404


def test_atom_feed_prefix_forwarding_and_zero_identity_echo(tmp_path):
    app, _ = _make_app(tmp_path)
    client = app.test_client()

    headers = {
        'X-Forwarded-Prefix': '/alpha',
        'X-Remote-Email': 'secret-owner@gmail.com',
    }
    home = client.get('/', headers=headers)
    assert home.status_code == 200
    html = home.get_data(as_text=True)
    assert 'secret-owner@gmail.com' not in html
    assert 'href="/alpha/nvda"' in html
    assert 'href="/alpha/feed.xml"' in html
    assert 'href="/alpha/watchlist"' in html
    assert 'Set-Cookie' not in home.headers

    dossier = client.get('/nvda/dossier', headers=headers)
    assert 'src="/alpha/nvda/charts/fig1.png?v=' in dossier.get_data(as_text=True)

    feed = client.get('/feed.xml', headers=headers)
    assert feed.status_code == 200
    assert feed.mimetype == 'application/atom+xml'
    root = ET.fromstring(feed.data)
    xml_text = feed.get_data(as_text=True)
    assert 'secret-owner@gmail.com' not in xml_text
    assert '/alpha/nvda/updates/2026-11-18-q3-results' in xml_text
    assert 'personal research' in xml_text.lower()
    assert 'not financial' in xml_text.lower()
    assert root.tag.endswith('feed')


def test_sitewide_personal_research_and_no_financial_advice_disclaimer(tmp_path):
    app, _ = _make_app(tmp_path)
    client = app.test_client()

    for path in (
        '/',
        '/watchlist',
        '/updates',
        '/nvda',
        '/nvda/updates',
        '/nvda/updates/2026-11-18-q3-results',
        '/nvda/dossier',
    ):
        resp = client.get(path)
        assert resp.status_code == 200
        html = resp.get_data(as_text=True).lower()
        assert 'class="alpha-disclaimer"' not in html
        assert 'class="alpha-footer-disclaimer"' in html
        assert 'personal research' in html
        assert 'not financial' in html
        assert 'not a registered investment adviser' in html


def test_home_truncates_updates_and_watchlist(tmp_path, monkeypatch):
    from alpha import routes

    app, _db = _make_app(tmp_path)
    monkeypatch.setattr(routes, 'HOME_UPDATE_LIMIT', 1)
    monkeypatch.setattr(routes, 'HOME_WATCHLIST_LIMIT', 0)
    html = app.test_client().get('/').get_data(as_text=True)
    assert html.count('class="brief-row"') == 1
    assert 'class="watch-row"' not in html
    assert 'All 1 stocks' in html


def test_chart_route_returns_404_for_unknown_ticker(tmp_path):
    app, _ = _make_app(tmp_path)
    client = app.test_client()
    assert client.get('/nonexistent/charts/fig1.png').status_code == 404


def test_uppercase_ticker_redirects_to_canonical_lowercase_url(tmp_path):
    app, _ = _make_app(tmp_path)
    client = app.test_client()
    for path, target in (
        ('/NVDA', '/nvda'),
        ('/NVDA/dossier', '/nvda/dossier'),
        ('/Nvda/updates/2026-11-18-q3-results', '/nvda/updates/2026-11-18-q3-results'),
    ):
        resp = client.get(path)
        assert resp.status_code == 302
        assert resp.headers['Location'] == target
