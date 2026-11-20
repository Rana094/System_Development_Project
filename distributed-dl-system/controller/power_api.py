"""Admin-only routes; existing portal session and CSRF middleware run first."""
from flask import abort, jsonify, request, session
import portal_admin
from power_recovery import PowerError


def register_power_api(app, manager, directory):
    @app.before_request
    def power_access():
        if request.path.startswith('/api/power/') and not portal_admin.is_admin(directory, session.get('owner')):
            abort(403, 'Administrator access required for remote recovery')

    @app.errorhandler(PowerError)
    def power_error(error):
        return jsonify(error=str(error)), error.code

    @app.get('/api/power/nodes')
    def power_nodes():
        return jsonify(manager.overview())

    @app.get('/api/power/nodes/<node_id>')
    def power_node(node_id):
        view = manager.overview()
        found = next((n for n in view['nodes'] if n['id'] == node_id), None)
        if found is None:
            abort(404, 'Worker not found')
        return jsonify(mode=view['mode'], simulated=view['simulated'], node=found)

    @app.post('/api/power/nodes/<node_id>/wake')
    def power_wake(node_id):
        if request.content_length is None or request.content_length > 1024:
            abort(400, 'Expected a small JSON confirmation')
        return jsonify(manager.wake(node_id, session['owner'], request.get_json())), 202

    @app.get('/api/power/requests/<request_id>')
    def power_request(request_id):
        found = manager.repo.request(request_id)
        if found is None:
            abort(404, 'Recovery request not found')
        return jsonify(found)

    @app.get('/api/power/history')
    def power_history():
        try:
            limit, offset = int(request.args.get('limit', '20')), int(request.args.get('offset', '0'))
        except ValueError:
            abort(400, 'Invalid pagination')
        if not 1 <= limit <= 100 or not 0 <= offset <= 100000:
            abort(400, 'Invalid pagination')
        rows = manager.repo.query('SELECT id FROM power_recovery_requests ORDER BY requested_at DESC,id DESC LIMIT ? OFFSET ?', (limit + 1, offset))
        return jsonify(items=[manager.repo.request(r['id']) for r in rows[:limit]],
                       has_more=len(rows) > limit, offset=offset, limit=limit)
