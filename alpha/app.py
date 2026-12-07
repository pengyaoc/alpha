"""Alpha app factory and local development server (`python -m alpha.app`)."""
from __future__ import annotations

import logging

from flask import Flask, render_template, request

from alpha import config
from alpha.models import AlphaDatabase
from alpha.render import format_inline, render_blocks, status_pill
from alpha.routes import bp
from alpha.web import CACHE_DEFAULT, CACHE_IMMUTABLE, install_web_basics


def create_app(content_db: AlphaDatabase | None = None) -> Flask:
    """Create the public Alpha Flask app (zero sign-in, zero user database)."""
    app = Flask(__name__)
    app.config['CONTENT_DB'] = content_db or AlphaDatabase(config.DATABASE_PATH)
    app.register_blueprint(bp)
    app.jinja_env.globals.update(render_blocks=render_blocks, format_inline=format_inline, status_pill=status_pill)

    @app.errorhandler(404)
    def not_found(_err):
        return render_template('not_found.html'), 404

    @app.after_request
    def default_public_headers(response):
        response.headers.setdefault('X-Content-Type-Options', 'nosniff')
        response.headers.setdefault('Referrer-Policy', 'same-origin')
        if request.endpoint == 'static' and response.status_code in (200, 304):
            filename = (request.view_args or {}).get('filename', '')
            version = request.args.get('v')
            current = app.jinja_env.globals['asset_v'](filename)
            response.headers['Cache-Control'] = CACHE_IMMUTABLE if version and current == f'?v={version}' else CACHE_DEFAULT
        else:
            response.headers.setdefault('Cache-Control', CACHE_DEFAULT)
        return response

    # Registered after the header hook so gzip runs first (after_request hooks run in reverse).
    install_web_basics(app)
    return app


def main():
    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    create_app().run(host=config.HOST, port=config.PORT, debug=False)


if __name__ == '__main__':
    main()
