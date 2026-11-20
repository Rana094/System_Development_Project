from flask import Blueprint, current_app

from .responses import success

api = Blueprint('monitoring_api', __name__, url_prefix='/api/monitoring/v1')


@api.get('/health')
def health():
    return success({'status': 'ok', 'service': 'monitoring-lab'})


@api.get('/capabilities')
def capabilities():
    settings=current_app.config['MONITORING_SETTINGS']
    demo = settings.mode in ('demo','hybrid')
    live = settings.mode!='demo' and any(node.agent_url or node.sidecar_url for node in settings.live.nodes)
    return success({
        'mode': current_app.config['MONITORING_SETTINGS'].mode,
        'phase': 8,
        'features': {'health': True, 'capabilities': True, 'page_shell': True,
                     'authentication': demo, 'demo_dashboards': demo, 'nfs_dashboard': demo, 'cache_explorer': demo, 'metrics': demo, 'history': demo,
                     'experiments': demo, 'reports': demo, 'job_analytics': demo, 'scheduler_decisions': demo,
                     'recovery_monitoring': True, 'demo_recovery_actions': settings.mode=='demo', 'alerts': settings.mode=='demo',
                     'live_power_controls': False,
                     'live_monitoring': True, 'collectors': live, 'live_sources': live, 'power_control': False},
    })
