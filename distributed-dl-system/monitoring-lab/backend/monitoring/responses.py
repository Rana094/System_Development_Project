from datetime import datetime, timezone

from flask import current_app, g, jsonify


class ApiError(Exception):
    def __init__(self, status, code, message):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message


def envelope():
    return {
        'api_version': '1', 'request_id': g.request_id,
        'mode': current_app.config['MONITORING_SETTINGS'].mode,
        'generated_at': datetime.now(timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z'),
    }


def success(data, *, partial=False, warnings=None):
    return jsonify(**envelope(), data=data,
                   meta={'partial': partial, 'next_cursor': None, 'warnings': warnings or []})


def failure(code, message, status, *, retryable=False):
    return jsonify(**envelope(), error={
        'code': code, 'message': message, 'retryable': retryable,
    }), status
