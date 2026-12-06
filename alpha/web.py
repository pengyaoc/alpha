"""Web basics: reverse-proxy prefix support, response gzip, and content-hash cache busting."""
import gzip
import os
import zlib
from pathlib import Path

from flask import Flask, request


class PrefixMiddleware:
    """WSGI middleware letting this app be reverse-proxied under a URL prefix
    (e.g. Apache's `ProxyPass /alpha/ http://127.0.0.1:5004/`). Reads
    X-Forwarded-Prefix and applies it as SCRIPT_NAME so url_for() and
    request.script_root emit correctly prefixed URLs everywhere.
    """

    def __init__(self, wsgi_app):
        self.wsgi_app = wsgi_app

    def __call__(self, environ, start_response):
        prefix = environ.get('HTTP_X_FORWARDED_PREFIX', '')
        if prefix:
            environ['SCRIPT_NAME'] = prefix
            path_info = environ.get('PATH_INFO', '')
            if path_info.startswith(prefix):
                environ['PATH_INFO'] = path_info[len(prefix):] or '/'
        return self.wsgi_app(environ, start_response)


def gzip_response(response):
    """Gzip HTML/JSON responses above 1 KB when the client accepts gzip."""
    if (
        response.status_code != 200
        or response.direct_passthrough
        or response.is_streamed
        or 'Content-Encoding' in response.headers
        or response.mimetype not in ('text/html', 'application/json')
        or 'gzip' not in request.headers.get('Accept-Encoding', '').lower()
    ):
        return response
    data = response.get_data()
    if len(data) < 1024:
        return response
    response.set_data(gzip.compress(data, compresslevel=6, mtime=0))
    response.headers['Content-Encoding'] = 'gzip'
    response.vary.add('Accept-Encoding')
    return response


def make_asset_v(app: Flask, static_dir_override_env: str):
    """Build the `asset_v` Jinja helper emitting `?v=<crc32>` for static files."""

    def resolve(filename: str):
        override = os.environ.get(static_dir_override_env)
        if override:
            return Path(override) / filename
        if not app.static_folder:
            return None
        return Path(app.static_folder) / filename

    def asset_v(filename: str) -> str:
        path = resolve(filename)
        if not path or not path.exists():
            return ''
        try:
            content = path.read_bytes()
        except OSError:
            return ''
        return f'?v={zlib.crc32(content)}'

    return asset_v


def install_web_basics(app: Flask, static_dir_override_env: str) -> None:
    """Wrap `app` with PrefixMiddleware, gzip hook, and `asset_v` Jinja helper.

    Call after registering cache-header after_request hooks so gzip runs before
    checksum/ETag headers are computed.
    """
    app.wsgi_app = PrefixMiddleware(app.wsgi_app)
    app.after_request(gzip_response)
    app.jinja_env.globals['asset_v'] = make_asset_v(app, static_dir_override_env)
