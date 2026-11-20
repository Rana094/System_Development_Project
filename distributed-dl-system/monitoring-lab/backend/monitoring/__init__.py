"""Independent application factory. No collectors or original application imports."""
from pathlib import Path
import uuid

from flask import Flask, abort, g, send_from_directory
from werkzeug.exceptions import HTTPException

from .api import api
from . import dashboard_api  # Register the bounded demo routes before blueprint setup.
from . import nfs_api
from . import cache_api
from . import job_api
from . import operations_api
from . import experiment_api
from . import live_api
from .live_runtime import LiveRuntime
from .config import PROJECT_ROOT, load_settings
from .database import initialize_database
from .demo_auth import session_key
from .responses import ApiError, failure


def create_app(overrides=None):
    settings = load_settings(overrides)
    app = Flask(__name__, static_folder=None)
    app.extensions['live_runtime']=LiveRuntime(settings.live)
    app.config.update(MONITORING_SETTINGS=settings, MAX_CONTENT_LENGTH=64 * 1024,
                      TESTING=bool((overrides or {}).get('TESTING', False)))
    initialize_database(settings)
    app.secret_key = session_key(settings)
    app.config.update(SESSION_COOKIE_NAME='monitoring_lab_demo', SESSION_COOKIE_PATH='/api/monitoring/v1',
                      SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Strict',
                      SESSION_REFRESH_EACH_REQUEST=False, PERMANENT_SESSION_LIFETIME=8 * 3600)
    app.register_blueprint(api)
    dist = PROJECT_ROOT / 'frontend/dist'

    @app.before_request
    def request_id():
        g.request_id = uuid.uuid4().hex

    @app.after_request
    def headers(response):
        response.headers['X-Request-ID'] = g.request_id
        response.headers['Cache-Control'] = 'no-store'
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['Content-Security-Policy'] = (
            "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
            "connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        return response

    @app.errorhandler(HTTPException)
    def http_error(error):
        messages = {400: ('BAD_REQUEST', 'Invalid request.'),
                    404: ('NOT_FOUND', 'Resource not found.'),
                    405: ('METHOD_NOT_ALLOWED', 'Method not allowed.'),
                    413: ('PAYLOAD_TOO_LARGE', 'Request body exceeds the allowed size.'),
                    503: ('FRONTEND_UNAVAILABLE', 'Build the monitoring frontend before opening this page.')}
        code, message = messages.get(error.code, ('REQUEST_ERROR', 'Request could not be completed.'))
        response, status = failure(code, message, error.code, retryable=error.code == 503)
        if error.code == 405:
            response.headers['Allow'] = ', '.join(error.valid_methods or [])
        return response, status

    @app.errorhandler(ApiError)
    def api_error(error):
        return failure(error.code, error.message, error.status, retryable=error.status == 503)

    @app.errorhandler(Exception)
    def internal_error(error):
        app.logger.exception('Monitoring request failed')
        return failure('INTERNAL_ERROR', 'An internal monitoring error occurred.', 500, retryable=True)

    @app.get('/assets/<path:filename>')
    def assets(filename):
        return send_from_directory(dist / 'assets', filename)

    @app.get('/', defaults={'path': ''})
    @app.get('/<path:path>')
    def frontend(path):
        # API/asset misses must never be returned as a successful SPA document.
        if path == 'api' or path.startswith(('api/', 'assets/')) or Path(path).suffix:
            abort(404)
        if not (dist / 'index.html').is_file():
            abort(503)
        return send_from_directory(dist, 'index.html')

    return app
