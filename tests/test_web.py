import gzip

from flask import Flask, Response

from alpha.web import PrefixMiddleware, install_web_basics


def test_prefix_middleware_honours_forwarded_prefix():
    app = Flask(__name__)
    app.wsgi_app = PrefixMiddleware(app.wsgi_app)

    @app.route('/ping')
    def ping():
        return 'ok'

    client = app.test_client()
    res = client.get('/alpha/ping', headers={'X-Forwarded-Prefix': '/alpha'})
    assert res.status_code == 200
    assert res.data == b'ok'


def test_gzip_response_compresses_large_html_and_leaves_small_untouched():
    app = Flask(__name__)
    install_web_basics(app, 'ALPHA_STATIC_DIR_OVERRIDE')

    @app.route('/big')
    def big():
        return Response('x' * 2048, mimetype='text/html')

    @app.route('/small')
    def small():
        return Response('hi', mimetype='text/html')

    client = app.test_client()
    big_res = client.get('/big', headers={'Accept-Encoding': 'gzip'})
    assert big_res.headers.get('Content-Encoding') == 'gzip'
    assert gzip.decompress(big_res.data) == b'x' * 2048

    small_res = client.get('/small', headers={'Accept-Encoding': 'gzip'})
    assert 'Content-Encoding' not in small_res.headers


def test_asset_v_hashes_content_and_respects_override(tmp_path, monkeypatch):
    static_dir = tmp_path / 'static'
    (static_dir / 'css').mkdir(parents=True)
    target = static_dir / 'css' / 'test.css'
    target.write_text('body { color: #000; }', encoding='utf-8')

    app = Flask(__name__, static_folder=str(static_dir))
    install_web_basics(app, 'ALPHA_STATIC_DIR_OVERRIDE')
    asset_v = app.jinja_env.globals['asset_v']

    first = asset_v('css/test.css')
    assert first.startswith('?v=')
    assert asset_v('css/missing.css') == ''

    override_dir = tmp_path / 'override'
    (override_dir / 'css').mkdir(parents=True)
    (override_dir / 'css' / 'test.css').write_text('body { color: #fff; }', encoding='utf-8')
    monkeypatch.setenv('ALPHA_STATIC_DIR_OVERRIDE', str(override_dir))
    assert asset_v('css/test.css') != first
