"""Disposable SQLite, deterministic clock and transports; no worker or relay access."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import threading
import types
import unittest
from unittest.mock import patch, Mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'controller'))
sys.path.insert(0, str(ROOT))
from power_config import PowerSettings, load_settings
from power_recovery import PowerRecoveryManager, PowerError, probe_node
from power_repository import PowerRecoveryRepository
from power_transport import utc, MockPowerTransport, MQTTTransport

NODES = [dict(id='pi01', ip='127.0.0.2', port=5000), dict(id='pi02', ip='127.0.0.3', port=5001),
         dict(id='pi03', ip='127.0.0.4', port=5001)]


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / 'jobs.db'
        self.now = 1800000000.0
        self.health = {n['id']: 'OFFLINE' for n in NODES}
        self.manager = self.make()

    def make(self, settings=None, transport=None):
        manager = PowerRecoveryManager(self.path, lambda: NODES, settings=settings or PowerSettings(mock_delay=0),
                                       probe=lambda n: dict(status=self.health[n['id']], healthy=self.health[n['id']] == 'ONLINE', current_job=None),
                                       clock=lambda: self.now, transport=transport)
        self.addCleanup(manager.close)
        return manager

    def wake(self, node='pi02'):
        return self.manager.wake(node, 'operator', {'confirmed_shutdown': True, 'expected_mode': 'mock'})

    def test_registry_and_real_status_independent_of_simulation(self):
        self.health['pi02'] = 'ONLINE'
        view = self.manager.overview()
        self.assertEqual([n['id'] for n in view['nodes']], ['pi01', 'pi02', 'pi03'])
        two = view['nodes'][1]
        self.assertEqual(two['agent_status'], 'ONLINE')
        self.assertEqual(two['esp32']['status'], 'CONNECTED')
        self.assertEqual(two['physical_power_state'], 'UNKNOWN')
        self.assertFalse(two['can_wake'])
        self.assertTrue(view['simulated'])

    def test_online_and_unknown_are_blocked_even_with_confirmation(self):
        for state in ('ONLINE', 'UNKNOWN'):
            self.health['pi02'] = state
            with self.assertRaises(PowerError): self.wake()
        self.assertEqual(self.manager.transport.sent, [])

    def test_no_automatic_pulse_when_offline(self):
        for _ in range(3):
            self.manager.overview(); self.manager.tick()
        self.assertEqual(self.manager.transport.sent, [])
        self.assertEqual(self.manager.repo.query('SELECT * FROM power_recovery_requests'), [])

    def test_confirmation_and_payload_validation(self):
        for payload in ({}, None, [], {'confirmed_shutdown': False}, {'confirmed_shutdown': 1},
                        {'confirmed_shutdown': True, 'topic': 'evil'}, {'confirmed_shutdown': 'true'}):
            with self.assertRaises(PowerError): self.manager.wake('pi02', 'operator', payload)
        with self.assertRaises(PowerError): self.wake('not-enrolled')
        self.assertEqual(self.manager.transport.sent, [])

    def test_mock_disconnection_and_disabled_device_block(self):
        self.manager = self.make(PowerSettings(devices={'pi02': dict(device_id='esp32-pi02', scenario='disconnected')}))
        with self.assertRaises(PowerError): self.wake()
        self.manager = self.make(PowerSettings(devices={'pi02': dict(device_id='esp32-pi02', enabled=False)}))
        with self.assertRaises(PowerError): self.wake()

    def test_lifecycle_audit_only_healthy_worker_completes(self):
        request = self.wake()
        self.assertEqual(request['status'], 'DISPATCHED')
        self.manager.tick()
        waiting = self.manager.repo.request(request['id'])
        self.assertEqual(waiting['status'], 'WAITING_FOR_NODE')
        self.assertIsNone(waiting['worker_recovered_at'])
        self.now += 8; self.health['pi02'] = 'ONLINE'; self.manager.tick()
        result = self.manager.repo.request(request['id'])
        self.assertEqual(result['status'], 'RECOVERED')
        self.assertEqual(result['recovery_duration'], 8)
        self.assertEqual([e['status'] for e in result['events']], ['REQUESTED','VALIDATED','DISPATCHED',
                         'DEVICE_ACKNOWLEDGED','PULSE_REPORTED','WAITING_FOR_NODE','RECOVERED'])
        self.assertEqual(result['requested_by'], 'operator')

    def test_overlapping_requests_block_and_cooldown_survives_restart(self):
        first = self.wake()
        with self.assertRaises(PowerError): self.wake()
        self.manager.tick(); self.now += 121; self.manager.tick()
        self.assertEqual(self.manager.repo.request(first['id'])['status'], 'TIMED_OUT')
        self.manager = self.make()
        second = self.wake()
        self.manager = self.make()  # ambiguous in-flight request becomes failed, never resent
        with self.assertRaises(PowerError) as caught: self.wake()
        self.assertEqual(caught.exception.code, 429)
        self.assertEqual(self.manager.repo.request(second['id'])['status'], 'FAILED')
        self.assertEqual(self.manager.transport.sent, [])

    def test_simultaneous_threads_only_one_command(self):
        barrier = threading.Barrier(5)
        def run(_):
            barrier.wait()
            try: return self.wake()['id']
            except PowerError: return None
        with ThreadPoolExecutor(max_workers=5) as pool:
            results = list(pool.map(run, range(5)))
        self.assertEqual(sum(r is not None for r in results), 1)
        self.assertEqual(len(self.manager.transport.sent), 1)

    def test_database_unique_active_index_and_migration_preserve_existing_data(self):
        with sqlite3.connect(self.path) as db:
            db.execute('CREATE TABLE jobs(job_id TEXT PRIMARY KEY, checkpoint TEXT)')
            db.execute("INSERT INTO jobs VALUES('existing','keep-this-checkpoint')")
        request = self.wake()
        PowerRecoveryRepository(self.path)
        with sqlite3.connect(self.path) as db:
            self.assertEqual(db.execute('SELECT * FROM jobs').fetchone(), ('existing', 'keep-this-checkpoint'))
            with self.assertRaises(sqlite3.IntegrityError):
                db.execute('''INSERT INTO power_recovery_requests
                    (id,node_id,device_id,mode,requested_by,requested_at,status,expires_at,confirmation_source)
                    VALUES('duplicate','pi02','x','mock','other',1,'REQUESTED',2,'test')''')
        self.assertEqual(self.manager.repo.request(request['id'])['status'], 'DISPATCHED')

    def test_unique_command_ids_bounded_duration_and_expiry(self):
        self.wake('pi01'); self.wake('pi02')
        commands = self.manager.transport.sent
        self.assertNotEqual(commands[0]['request_id'], commands[1]['request_id'])
        self.assertEqual(commands[0]['duration_ms'], 350)
        self.assertEqual(commands[0]['expires_at'], utc(self.now + 10))
        self.assertEqual(commands[0]['action'], 'power_button_pulse')

    def test_duplicate_out_of_order_stale_wrong_device_and_retained_ack(self):
        request = self.wake()
        command = self.manager.transport.sent[0]
        ack = dict(command, device_id='mock-pi02', status='pulse_executed', timestamp=utc(self.now))
        for changes in (dict(device_id='evil'),dict(node_id='pi01'),dict(boot_id='old'),
                        dict(session_id='old'),dict(timestamp=utc(self.now - 31))):
            self.manager.receive('pi02', 'ack', dict(ack, **changes))
        self.manager.receive('pi02', 'ack', ack, retained=True)
        self.assertEqual(self.manager.repo.request(request['id'])['status'], 'DISPATCHED')
        self.manager.receive('pi02', 'ack', ack)
        self.manager.receive('pi02', 'ack', ack)
        self.manager.receive('pi02', 'ack', dict(ack, status='accepted'))
        result = self.manager.repo.request(request['id'])
        self.assertEqual(result['status'], 'WAITING_FOR_NODE')
        self.assertEqual(len(result['events']), 6)

    def test_expired_pulse_receipt_is_rejected(self):
        request = self.wake(); self.now += 12
        command = self.manager.transport.sent[0]
        self.manager.receive('pi02', 'ack', dict(command, status='pulse_executed', timestamp=utc(self.now)))
        self.assertEqual(self.manager.repo.request(request['id'])['status'], 'DISPATCHED')

    def test_rejection_ack_timeout_and_worker_timeout(self):
        for scenario, advance in (('reject', 0), ('ack_timeout', 16), ('worker_timeout', 121)):
            with self.subTest(scenario=scenario):
                self.path = Path(self.tmp.name) / (scenario + '.db')
                self.manager = self.make(PowerSettings(mock_delay=0, devices={'pi02': dict(device_id='esp32-pi02', scenario=scenario)}))
                request = self.wake(); self.manager.tick(); self.now += advance; self.manager.tick()
                self.assertEqual(self.manager.repo.request(request['id'])['status'], 'FAILED' if scenario == 'reject' else 'TIMED_OUT')
                self.assertEqual(len(self.manager.transport.sent), 1)

    def test_simulated_recovery_never_fakes_online_or_real_recovery(self):
        self.manager = self.make(PowerSettings(mock_delay=0, devices={'pi02': dict(device_id='esp32-pi02', scenario='recover')}))
        request = self.wake(); self.manager.tick()
        result = self.manager.repo.request(request['id'])
        self.assertEqual(result['status'], 'SIMULATED_RECOVERY')
        self.assertIsNone(result['worker_recovered_at'])
        self.assertEqual(self.manager.overview()['nodes'][1]['agent_status'], 'OFFLINE')

    def test_mock_never_constructs_mqtt(self):
        with patch('power_recovery.MQTTTransport', side_effect=AssertionError('No hardware transport')):
            manager = self.make(); manager.wake('pi01', 'operator', {'confirmed_shutdown': True, 'expected_mode': 'mock'}); manager.tick()

    def test_config_bounds_invalid_mode_and_topic_ids_fail_closed(self):
        for settings in (dict(mode='real'), dict(pulse_ms=5000), dict(cooldown=0),
                         dict(devices={'pi/+/cmd':dict(device_id='evil')}),
                         dict(devices={'pi01':dict(device_id='one'),'pi02':dict(device_id='one')})):
            with self.assertRaises(ValueError): PowerSettings(**settings)
        with patch.dict(os.environ, {'POWER_RECOVERY_MODE':'invalid'}):
            with self.assertRaises(ValueError): load_settings()

    def test_confirmation_is_bound_to_displayed_mode(self):
        with self.assertRaises(PowerError):
            self.manager.wake('pi02','operator',{'confirmed_shutdown':True,'expected_mode':'mqtt'})
        self.assertEqual(self.manager.transport.sent,[])

    def test_real_device_needs_fresh_nonretained_synced_heartbeat(self):
        transport=Mock(simulated=False,connected=True)
        settings=PowerSettings(mode='mqtt',devices={'pi02':dict(device_id='esp32-pi02')})
        self.manager=self.make(settings,transport)
        def wake():return self.manager.wake('pi02','operator',{'confirmed_shutdown':True,'expected_mode':'mqtt'})
        with self.assertRaises(PowerError):wake()
        heartbeat=dict(node_id='pi02',device_id='esp32-pi02',boot_id='b1',session_id='s1',clock_synced=True,timestamp=utc(self.now))
        self.manager.receive('pi02','heartbeat',heartbeat,retained=True)
        with self.assertRaises(PowerError):wake()
        self.manager.receive('pi02','heartbeat',dict(heartbeat,clock_synced=False))
        with self.assertRaises(PowerError):wake()
        self.manager.receive('pi02','heartbeat',heartbeat)
        self.assertEqual(self.manager._device('pi02')['status'],'CONNECTED')
        self.manager.receive('pi02','heartbeat',dict(heartbeat,session_id='replayed'))
        self.assertEqual(self.manager._device('pi02')['session_id'],'s1')
        self.now+=31
        with self.assertRaises(PowerError):wake()
        heartbeat['timestamp']=utc(self.now);self.manager.receive('pi02','heartbeat',heartbeat)
        request=wake();self.assertEqual(request['status'],'DISPATCHED')
        transport.publish.assert_called_once()
        self.manager.disconnected();self.assertEqual(self.manager._device('pi02')['status'],'DISCONNECTED')
        self.manager.receive('pi02','availability',dict(heartbeat,status='online'))
        self.assertEqual(self.manager._device('pi02')['status'],'DISCONNECTED')

    def test_user_rate_limit_across_nodes(self):
        self.manager.nodes=lambda:[dict(id='worker'+str(i),ip='127.0.0.2',port=5000) for i in range(6)]
        self.manager.probe=lambda n:dict(status='OFFLINE',healthy=False,current_job=None)
        for i in range(5):self.manager.wake('worker'+str(i),'operator',{'confirmed_shutdown':True,'expected_mode':'mock'})
        with self.assertRaises(PowerError) as error:
            self.manager.wake('worker5','operator',{'confirmed_shutdown':True,'expected_mode':'mock'})
        self.assertEqual(error.exception.code,429)

    def test_recovery_survives_restart_without_any_resend(self):
        request = self.wake(); self.manager.tick()
        self.manager = self.make(); self.health['pi02'] = 'ONLINE'; self.manager.tick()
        self.assertEqual(self.manager.repo.request(request['id'])['status'], 'RECOVERED')
        self.assertEqual(self.manager.transport.sent, [])


class AgentProbeTests(unittest.TestCase):
    def test_both_endpoints_and_identity_required(self):
        client = Mock()
        def reply(data):
            response = Mock(); response.json.return_value = data; return response
        health = dict(node='pi02', status='ONLINE')
        resources = dict(node='pi02',status='ONLINE',cpu={},memory={},current_job={'job_id':'j','attempt_token':'secret'})
        with patch('power_recovery.requests.Session') as factory:
            factory.return_value.__enter__.return_value = client
            client.get.side_effect = [reply(health), reply(resources)]
            self.assertTrue(probe_node(NODES[1])['healthy'])
            self.assertEqual(client.get.call_count, 2)
            client.get.side_effect = [reply(health), reply(dict(resources,node='wrong'))]
            self.assertEqual(probe_node(NODES[1])['status'], 'UNKNOWN')

            import requests
            client.get.side_effect = requests.ConnectionError()
            self.assertEqual(probe_node(NODES[1])['status'], 'OFFLINE')
            client.get.side_effect = [reply(health), requests.Timeout()]
            self.assertEqual(probe_node(NODES[1])['status'], 'UNKNOWN')


class MQTTAdapterTests(unittest.TestCase):
    def test_paho_v2_callbacks_tls_expiry_nonretained_qos0_and_no_offline_queue(self):
        # Stub network client, execute the actual adapter; optional Paho not needed.
        client=Mock();client.is_connected.return_value=True;client.publish.return_value.rc=0
        mqtt=types.ModuleType('paho.mqtt.client')
        mqtt.CallbackAPIVersion=types.SimpleNamespace(VERSION2=2);mqtt.MQTTv5=5;mqtt.MQTT_ERR_SUCCESS=0
        mqtt.Client=Mock(return_value=client)
        class Properties:
            def __init__(self,kind):self.kind=kind
        properties=types.ModuleType('paho.mqtt.properties');properties.Properties=Properties
        packets=types.ModuleType('paho.mqtt.packettypes');packets.PacketTypes=types.SimpleNamespace(CONNECT=1,PUBLISH=3)
        modules={'paho':types.ModuleType('paho'),'paho.mqtt':types.ModuleType('paho.mqtt'),
                 'paho.mqtt.client':mqtt,'paho.mqtt.properties':properties,'paho.mqtt.packettypes':packets}
        env=dict(POWER_MQTT_HOST='broker',POWER_MQTT_USERNAME='controller',POWER_MQTT_PASSWORD='not-real',POWER_MQTT_CA='/tmp/test-ca')
        settings=PowerSettings(mode='mqtt',devices={'pi02':dict(device_id='esp32-pi02')})
        with patch.dict(sys.modules,modules),patch.dict(os.environ,env):
            transport=MQTTTransport(settings);receive,disconnected=Mock(),Mock();transport.start(receive,disconnected)
        mqtt.Client.assert_called_once_with(2,client_id='dl-power-controller',protocol=5)
        client.tls_set.assert_called_once_with(ca_certs='/tmp/test-ca')
        self.assertTrue(client.connect_async.call_args.kwargs['clean_start'])
        self.assertEqual(client.connect_async.call_args.kwargs['properties'].SessionExpiryInterval,0)
        command=dict(node_id='pi02',device_id='esp32-pi02',expires_at=utc(2000000000))
        with patch('power_transport.time.time',return_value=1800000000):
            with self.assertRaises(ConnectionError):transport.publish('pi02',command)
            client.publish.assert_not_called()
            client.on_connect(client,None,None,0,None)
            transport.publish('pi02',command)
            args=client.publish.call_args
            self.assertEqual(args.args[0],'cluster/power/pi02/cmd')
            self.assertEqual(args.kwargs['qos'],0);self.assertFalse(args.kwargs['retain'])
            self.assertEqual(args.kwargs['properties'].MessageExpiryInterval,10)
            with self.assertRaises(ValueError):transport.publish('pi03',command)
        message=types.SimpleNamespace(topic='cluster/power/pi02/ack',payload=b'{}',retain=True)
        client.on_message(client,None,message);receive.assert_not_called()
        message.retain=False;client.on_message(client,None,message);receive.assert_called_once_with('pi02','ack',{},False)
        client.on_disconnect(client,None,None,0,None)
        self.assertFalse(transport.connected)
        with patch('power_transport.time.time',return_value=2100000000):
            with self.assertRaises(ValueError):transport.publish('pi02',command)
        transport.close()

    def test_firmware_validation_compiles_and_runs_without_esp32(self):
        source=r'''
        #include <assert.h>
        #include "power_protocol.h"
        int main(void) {
            power_command_t c={"6a79f021-1fcd-4ee8-a059-0f60e9d4c045","pi02","esp32-pi02","boot","session","power_button_pulse",100,110,350};
            #define VALID(clock,retain,busy,duplicate,up,since) power_command_valid(&c,"pi02","esp32-pi02","boot","session",101,clock,retain,busy,duplicate,up,since,60000)
            assert(VALID(true,false,false,false,70000,70000));
            assert(!VALID(false,false,false,false,70000,70000));
            assert(!VALID(true,true,false,false,70000,70000));
            assert(!VALID(true,false,true,false,70000,70000));
            assert(!VALID(true,false,false,true,70000,70000));
            assert(!VALID(true,false,false,false,100,70000));
            assert(!VALID(true,false,false,false,70000,100));
            c.duration_ms=5000;assert(!VALID(true,false,false,false,70000,70000));c.duration_ms=350;
            c.expires_at=100;assert(!VALID(true,false,false,false,70000,70000));c.expires_at=110;
            c.session_id="previous";assert(!VALID(true,false,false,false,70000,70000));c.session_id="session";
            c.request_id="invalid";assert(!VALID(true,false,false,false,70000,70000));
            return 0;
        }'''
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder);(path/'protocol.c').write_text(source)
            compile_result=subprocess.run(['cc','-std=c11','-Wall','-Wextra','-Werror','-I',str(ROOT/'firmware/esp32_power_controller/main'),str(path/'protocol.c'),'-o',str(path/'protocol')],capture_output=True,text=True)
            self.assertEqual(compile_result.returncode,0,compile_result.stderr)
            subprocess.run([str(path/'protocol')],check=True)


class PowerAPITests(unittest.TestCase):
    def setUp(self):
        import test_student_portal as students
        import student_portal as portal
        import portal_admin
        self.portal, self.roles = portal, portal_admin
        self.fixture = students.PortalTests(methodName='runTest'); self.fixture.setUp()
        self.addCleanup(self.fixture.tearDown)
        self.f = self.fixture
        self.manager = self.f.app.extensions['power_recovery']
        self.addCleanup(self.manager.close)
        self.manager.probe = lambda n: dict(status='OFFLINE',healthy=False,current_job=None)

    def grant(self):
        self.roles.set_admin(self.f.auth, 'alice', enabled=True)

    def test_anonymous_student_csrf_and_immediate_revoke(self):
        self.assertEqual(self.f.app.test_client().get('/api/power/nodes').status_code, 401)
        self.assertEqual(self.f.client.get('/api/power/nodes').status_code, 403)
        self.assertEqual(self.f.post('/api/power/nodes/pi02/wake',json={'confirmed_shutdown':True, 'expected_mode':'mock'}).status_code, 403)
        self.grant()
        self.assertEqual(self.f.client.post('/api/power/nodes/pi02/wake',json={'confirmed_shutdown':True, 'expected_mode':'mock'}).status_code, 403)
        self.assertEqual(self.f.client.get('/api/power/nodes').status_code, 200)
        self.roles.set_admin(self.f.auth, 'alice', enabled=False)
        self.assertEqual(self.f.client.get('/api/power/history').status_code, 403)

    def test_api_history_detail_errors_and_existing_dashboard(self):
        self.grant()
        response = self.f.post('/api/power/nodes/pi02/wake',json={'confirmed_shutdown':True, 'expected_mode':'mock'})
        self.assertEqual(response.status_code, 202, response.json)
        request_id = response.json['id']
        self.assertEqual(self.f.client.get('/api/power/requests/'+request_id).json['requested_by'], 'alice')
        self.assertEqual(self.f.client.get('/api/power/history?limit=1').json['items'][0]['id'], request_id)
        self.assertEqual(self.f.client.get('/api/power/nodes/pi02').json['node']['physical_power_state'], 'UNKNOWN')
        for path in ('/api/power/history?limit=1000','/api/power/history?offset=-1','/api/power/history?limit=abc'):
            self.assertEqual(self.f.client.get(path).status_code, 400)
        self.assertEqual(self.f.client.get('/api/power/nodes/unknown').status_code, 404)
        self.assertEqual(self.f.client.get('/api/power/requests/unknown').status_code, 404)
        self.assertEqual(self.f.client.get('/api/overview').status_code, 200)
        job = self.f.submit()
        self.assertEqual(self.f.client.get('/api/jobs/'+job).status_code, 200)
        self.assertEqual(self.f.client.get('/api/power/history').headers['Cache-Control'], 'no-store')

    def test_assignment_survives_unreachable_agent_and_never_exposes_worker_tokens(self):
        self.grant();job=self.f.submit()
        with self.manager.repo.connect() as db:
            db.execute("UPDATE jobs SET status='RUNNING' WHERE job_id=?",(job,))
            db.execute('INSERT INTO resource_reservations VALUES(?,?,?,?)',('pi02',job,'{}',1))
        view=self.f.client.get('/api/power/nodes').json
        self.assertEqual(next(n for n in view['nodes'] if n['id']=='pi02')['current_job'],job)
        with self.manager.repo.connect() as db:
            db.execute('DELETE FROM resource_reservations')
        self.manager.snapshots.clear()
        self.manager.probe=lambda n:dict(status='ONLINE',healthy=True,current_job=dict(job_id='old',status='COMPLETED',attempt_token='secret'))
        response=self.f.client.get('/api/power/nodes')
        self.assertTrue(all(n['current_job'] is None for n in response.json['nodes']))
        self.assertNotIn('secret',response.get_data(as_text=True))

    def test_frontend_harness(self):
        result = subprocess.run([os.environ.get('DL_NODE_BINARY','node'),str(ROOT/'tests/test_power_ui.cjs')],capture_output=True,text=True,timeout=15)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)


if __name__ == '__main__':
    unittest.main()
