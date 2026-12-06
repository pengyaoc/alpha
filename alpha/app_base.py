"""Alpha app factory: public, cache-friendly equity research server."""
from __future__ import annotations

import logging

from flask import Flask, render_template, request

from alpha import config
from alpha.models import AlphaDatabase
from alpha.render import format_inline, render_blocks
from alpha.routes import bp
from alpha.web import install_web_basics

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')


def create_app(content_db: AlphaDatabase | None = None) -> Flask:
    """Create the public Alpha Flask app (zero sign-in, zero user database)."""
    app = Flask(__name__, static_folder='static', template_folder='templates')
    app.config['CONTENT_DB'] = content_db or AlphaDatabase(config.DATABASE_PATH)
    app.config['IS_DEVELOPMENT'] = False

    app.register_blueprint(bp)
    app.jinja_env.globals['render_blocks'] = render_blocks
    app.jinja_env.globals['format_inline'] = format_inline

    @app.context_processor
    def inject_environment():
        return {'base_path': request.script_root, 'is_development': app.config['IS_DEVELOPMENT']}

    @app.errorhandler(404)
    def not_found(_err):
        return render_template('not_found.html', message='Company or page not found'), 404

    @app.after_request
    def default_public_headers(response):
        response.headers.setdefault('X-Content-Type-Options', 'nosniff')
        response.headers.setdefault('Referrer-Policy', 'same-origin')
        if request.endpoint == 'static' and response.status_code in (200, 304):
            filename = (request.view_args or {}).get('filename', '')
            version = request.args.get('v')
            expected = app.jinja_env.globals['asset_v'](filename)
            response.headers['Cache-Control'] = (
                'public, max-age=31536000, immutable'
                if version and expected == f'?v={version}'
                else 'public, max-age=300'
            )
        elif 'Cache-Control' not in response.headers:
            response.headers['Cache-Control'] = 'public, max-age=300'
        return response

    install_web_basics(app, 'ALPHA_STATIC_DIR_OVERRIDE')
    return app
