"""Read-only live adapters, kernel parsing, bounds, authorization and provenance."""
from pathlib import Path
from dataclasses import replace
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import copy
import io
import json
import socket
import sys
import tempfile
import os
import subprocess
import time
from urllib.request import Request,urlopen
import threading
import unittest
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'backend'));sys.path.insert(0,str(ROOT))
from monitoring import create_app
from monitoring.live_config import LiveConfig,NodeSource,load_live,endpoint
from monitoring.live_adapters import AgentAdapter,SidecarAdapter,live_window
from monitoring.live_runtime import LiveRuntime
from monitoring.live_transport import SourceError,get_json,LIMIT
from sidecar.linux_metrics import LinuxSampler,mount_stats,mount_info,cpu_ticks,cpu_percent,memory,network,rate
from sidecar.serve import SnapshotCache,make_server

AT=1795200000
ADMIN='admin-test-token-'+'a'*32;STUDENT='student-test-token-'+'b'*32;SIDECAR='sidecar-test-token-'+'c'*32
MOUNTINFO='24 1 8:1 / / rw,relatime - ext4 /dev/root rw\n40 24 0:42 / /srv/mlnfs/inputs ro,relatime - nfs4 192.0.2.200:/data ro,vers=4.1\n'
MOUNTSTATS='''device 192.0.2.200:/data mounted on /srv/mlnfs/inputs with fstype nfs4 statvers=1.1
 opts: ro,vers=4.1
 age: 100
 bytes: 999999 999999 0 0 10000 2000 4 2
 RPC iostats version: 1.1 p/v: 100003/4 (nfs)
 xprt: tcp 800 0 1 1 1 12 12 0 0 0
 per-op statistics
 READ: 10 12 0 100 10000 0 20 30 0
 WRITE: 2 2 0 2000 10 0 4 5 0
'''
PROC={'/proc/sys/kernel/random/boot_id':'boot-fixture-1','/proc/stat':'cpu 100 0 50 800 50 0 0 0 20 0\ncpu0 50 0 25 400 25 0 0 0 10 0\ncpu1 50 0 25 400 25 0 0 0 10 0\n',
      '/proc/meminfo':'MemTotal: 8000 kB\nMemAvailable: 3000 kB\nSwapTotal: 2000 kB\nSwapFree: 1500 kB\n',
      '/proc/uptime':'100.50 50.00','/proc/net/dev':'eth0: 1000 0 0 0 0 0 0 0 2000 0 0 0 0 0 0 0\n',
      '/proc/self/mountinfo':MOUNTINFO,'/proc/self/mountstats':MOUNTSTATS,
      '/sys/class/thermal/thermal_zone0/type':'cpu-thermal','/sys/class/thermal/thermal_zone0/temp':'45000'}


def sampler(node='pi01'):
    values=dict(PROC);clock=[AT,100.]
    def read(path):
        if path not in values:raise FileNotFoundError(path)
        return values[path]
    class FS:f_blocks=100;f_frsize=4096;f_bfree=40;f_bavail=30
    instance=LinuxSampler(node,reader=read,statvfs=lambda path:FS(),clock=lambda:clock[0],monotonic=lambda:clock[1],namespace=lambda:'mnt:[fixture-1]')
    return instance,values,clock


def pair():
    sample,values,clock=sampler();first=sample.sample();clock[0]+=10;clock[1]+=10
    values['/proc/stat']=values['/proc/stat'].replace('100 0 50 800','200 0 50 900').replace('50 0 25 400','100 0 25 450')
    values['/proc/net/dev']=values['/proc/net/dev'].replace('1000','2000').replace('2000 0 0 0 0 0 0 0\n','4000 0 0 0 0 0 0 0\n')
    values['/proc/self/mountstats']=values['/proc/self/mountstats'].replace('age: 100','age: 110').replace('10000 2000 4 2','11000 2500 4 2').replace('READ: 10 12','READ: 20 24').replace('WRITE: 2 2','WRITE: 4 4').replace('0 20 30 0','0 40 60 0').replace('0 4 5 0','0 8 10 0')
    return first,sample.sample()


def agent_data():
    return dict(node='pi01',status='ONLINE',timestamp=AT,cpu=dict(usage_percent=25,logical_cores=4),memory=dict(total_gb=8,used_gb=3,available_gb=5,usage_percent=37.5),disk=dict(total_gb=60,free_gb=40,usage_percent=33.3),temperature_c=48,network=dict(download_mbps=0,upload_mbps=10),current_job={'secret':'NEVER_EXPOSE'},allocation={'lease':'private'},ip='private')


class KernelParserTests(unittest.TestCase):
    def test_mount_payload_rpc_semantics_and_units(self):
        row=next(iter(mount_stats(MOUNTSTATS).values()));c=row['counters']
        self.assertEqual((c['read_payload_bytes_total'],c['write_payload_bytes_total']),(10000,2000))
        self.assertEqual((c['rpc_operations_total'],c['rpc_transmissions_total']),(12,14))
        self.assertEqual((c['rpc_rtt_microseconds_total'],c['rpc_rtt_observations_total']),(24000,12))
        self.assertNotEqual(c['read_payload_bytes_total'],999999)
    def test_mount_escapes_ipv6_missing_metrics_versions(self):
        text=MOUNTINFO.replace('192.0.2.200:/data','[2001:db8::1]:/data').replace('/srv/mlnfs/inputs','/srv/my\\040data')
        self.assertEqual(mount_info(text)[1]['mount_point'],'/srv/my data')
        row=next(iter(mount_stats(MOUNTSTATS.replace('statvers=1.1','statvers=9.0')).values()))
        self.assertTrue(all(v is None for v in row['counters'].values()))
        row=next(iter(mount_stats(MOUNTSTATS.split(' RPC')[0]).values()));self.assertIsNone(row['counters']['rpc_operations_total']);self.assertEqual(row['counters']['read_payload_bytes_total'],10000)
    def test_malformed_rpc_is_missing_not_zero(self):
        row=next(iter(mount_stats(MOUNTSTATS.replace('READ: 10 12','READ: 10 1')).values()))
        self.assertTrue(all(value is None for value in row['counters'].values()))
    def test_cpu_guest_exclusion_iowait_reset_and_zero(self):
        rows=cpu_ticks(PROC['/proc/stat']);self.assertEqual(sum(rows['cpu']),1000)
        self.assertEqual(cpu_percent(rows['cpu'],[200,0,50,900,50,0,0,0]),50)
        self.assertIsNone(cpu_percent(rows['cpu'],rows['cpu']));self.assertIsNone(cpu_percent(rows['cpu'],[200,0,50,900,49,0,0,0]))
        self.assertEqual(cpu_percent([0]*8,[0,0,0,1,0,0,0,0]),0)
    def test_ram_swap_and_missing_available(self):
        row=memory(PROC['/proc/meminfo']);self.assertEqual(row['total_bytes'],8192000);self.assertEqual(row['used_bytes'],5120000);self.assertEqual(row['swap_usage_percent'],25)
        self.assertIsNone(memory('MemTotal: 8000 kB')['used_bytes']);self.assertIsNone(memory('SwapTotal: 0 kB\nSwapFree: 0 kB')['swap_usage_percent'])
    def test_network_counter_scope_rate_reset_gap(self):
        self.assertEqual(network(PROC['/proc/net/dev'])['eth0'],(1000,2000));self.assertEqual(rate(100,200,10),80)
        for old,new,dt in ((None,1,10),(100,99,10),(100,200,0),(100,200,121)):self.assertIsNone(rate(old,new,dt))
    def test_sidecar_capture_and_no_nfs_statvfs(self):
        sample,values,clock=sampler();calls=[];sample.statvfs=lambda path:calls.append(path) or (_ for _ in ()).throw(OSError())
        first=sample.sample();self.assertEqual(calls,['/']);self.assertIsNone(first['cpu']['usage_percent']);self.assertIsNone(first['network'][0]['rx_bits_per_second']);self.assertEqual(first['temperature_c'],45)
        self.assertEqual(first['nfs'][0]['mount']['server_id'],'192.0.2.200');self.assertEqual(first['nfs'][0]['io_health'],'not_probed')
        values['/proc/self/mountinfo']=MOUNTINFO.replace(' - ext4 /dev/root rw',' - nfs 192.0.2.200:/root rw');calls.clear();sample.sample();self.assertEqual(calls,[])
    def test_missing_kernel_components_do_not_crash_or_zero(self):
        sample,values,clock=sampler();values.clear();row=sample.sample();self.assertIsNone(row['memory']);self.assertIsNone(row['uptime_seconds']);self.assertEqual(row['nfs_catalog_status'],'unavailable');self.assertTrue(row['component_errors'])
    def test_boot_remount_namespace_epochs(self):
        sample,values,clock=sampler();a=sample.sample();clock[0]+=10;clock[1]+=10;values['/proc/self/mountstats']=MOUNTSTATS.replace('age: 100','age: 1');b=sample.sample()
        self.assertNotEqual(a['nfs'][0]['counter_epoch'],b['nfs'][0]['counter_epoch'])
        values['/proc/sys/kernel/random/boot_id']='new-boot';c=sample.sample();self.assertNotEqual(b['nfs'][0]['counter_epoch'],c['nfs'][0]['counter_epoch'])
        sample.namespace=lambda:'mnt:[different]';d=sample.sample();self.assertNotEqual(c['nfs'][0]['mount']['mount_id'],d['nfs'][0]['mount']['mount_id'])
    def test_bounded_schema_and_counter_overflow(self):
        with self.assertRaises(ValueError):mount_info(MOUNTINFO*200)
        with self.assertRaises(ValueError):network('eth0: -1 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0')
        self.assertIsNone(next(iter(mount_stats(MOUNTSTATS.replace('10000 2000','18446744073709551616 2000')).values()))['counters']['read_payload_bytes_total'])


class AdapterRuntimeTests(unittest.TestCase):
    def setUp(self):
        self.node=NodeSource('pi01','http://127.0.0.1:5000',True,'http://127.0.0.1:8092',SIDECAR,'eth0');self.first,self.second=pair()
    def test_legacy_projection_approximation_and_private_fields(self):
        calls=[]
        def transport(url,path,**kw):calls.append(path);return agent_data()
        row=AgentAdapter(self.node,transport).resources();text=json.dumps(row)
        self.assertNotIn('NEVER_EXPOSE',text);self.assertNotIn('"allocation":',text);self.assertNotIn('private',text)
        self.assertEqual(row['metrics']['node.memory.total']['value'],8*1024**3);self.assertIn('rounded_gib_approximation',row['metrics']['node.memory.total']['quality_flags'])
        self.assertIsNone(row['metrics']['node.network.tx_rate']['value']);self.assertIsNone(row['metrics']['node.uptime']['value']);self.assertEqual(calls,['/resources'])
    def test_identity_and_nonfinite_schema_rejected(self):
        for data in (dict(agent_data(),node='pi02'),dict(agent_data(),temperature_c=float('nan'))):
            with self.assertRaises(SourceError):AgentAdapter(self.node,lambda *a,**k:data).resources()
        for key,value in [('origin','simulated'),('node_id','pi02'),('schema_version',9),('network',[{'interface':'bad\n'}])]:
            raw=dict(self.first,**{key:value})
            with self.assertRaises(SourceError):SidecarAdapter(self.node,lambda *a,**k:raw).snapshot()
    def test_live_nfs_protocol_preserves_actual_capture_and_unknown_request_time(self):
        from monitoring.live_adapters import LiveNfsCollector
        from monitoring.nfs_schema import NfsCollector
        collector=LiveNfsCollector(self.node,lambda *a,**kw:self.first)
        self.assertIsInstance(collector,NfsCollector)
        self.assertEqual(collector.sample(0)[0].observed_at,self.first['observed_at'])
        self.assertEqual(collector.sample(0)[0].origin,'actual')
    def test_sidecar_exact_counters_monotonic_delta_not_wall(self):
        a=SidecarAdapter(self.node,lambda *a,**kw:self.first).snapshot();b=SidecarAdapter(self.node,lambda *a,**kw:self.second).snapshot()
        window=live_window(a['nfs'][0],replace(b['nfs'][0],observed_at=b['observed_at']+500),100,110,30)
        self.assertEqual(window.values['nfs.read.payload_rate'],100);self.assertEqual(window.values['nfs.write.payload_rate'],50);self.assertAlmostEqual(window.values['nfs.rpc.rtt'],.002)
        self.assertEqual(window.values['nfs.rpc.retransmissions_rate'],.2)
    def test_runtime_is_inert_until_polled_and_history_has_baseline_gap(self):
        clock=[AT,100.];calls=[];raw=[self.first]
        def transport(url,path,**kw):calls.append((url,path));return {'node':'pi01','status':'ONLINE'} if path=='/health' else agent_data() if path=='/resources' else raw[0]
        runtime=LiveRuntime(LiveConfig((self.node,),admin_token=ADMIN),transport,lambda:clock[0],lambda:clock[1]);self.assertEqual(calls,[])
        runtime.poll_once();self.assertEqual(len(calls),3);self.assertEqual(runtime.node('pi01')['status'],'fresh')
        mount=self.first['nfs'][0]['mount']['mount_id'];self.assertIsNone(runtime.history('pi01','nfs.read.payload_rate',mount)['items'][0]['value'])
        raw[0]=self.second;clock[0]+=10;clock[1]+=10;runtime.poll_once();self.assertEqual(runtime.history('pi01','nfs.read.payload_rate',mount)['items'][-1]['value'],100)
        self.assertEqual(runtime.overview()['configured_workers'],1);self.assertEqual(runtime.node('pi02')['status'],'not_configured')
    def test_failure_staleness_no_fallback_gap_and_backoff(self):
        clock=[AT,100.];failed=[False];calls=[]
        def transport(url,path,**kw):
            calls.append(path)
            if path=='/v1/snapshot' and failed[0]:raise SourceError('connection_failed_or_timed_out')
            return {'node':'pi01','status':'ONLINE'} if path=='/health' else dict(agent_data(),timestamp=clock[0]) if path=='/resources' else self.first
        r=LiveRuntime(LiveConfig((self.node,),admin_token=ADMIN),transport,lambda:clock[0],lambda:clock[1]);r.poll_once();failed[0]=True;clock[0]+=10;clock[1]+=10;r.poll_once()
        node=r.node('pi01');self.assertEqual(node['status'],'stale');self.assertEqual(node['primary_source'],'sidecar');self.assertEqual(node['metrics']['node.memory.total']['source_id'],'sidecar:pi01');self.assertEqual(node['sources']['agent_health']['status'],'fresh')
        self.assertIsNone(r.history('pi01','node.memory.total')['items'][-1]['value']);before=len(calls);r.poll_once();self.assertEqual(before,len(calls))
    def test_stagnant_sidecar_clock_skew_and_source_isolation(self):
        clock=[AT,100.]
        r=LiveRuntime(LiveConfig((self.node,replace(self.node,id='pi02')),admin_token=ADMIN),lambda *a,**k:self.first,lambda:clock[0],lambda:clock[1]);r.poll_once();clock[0]+=40;clock[1]+=40;r.poll_once()
        self.assertEqual(r.node('pi01')['status'],'stale');self.assertEqual(r.node('pi02')['status'],'unavailable')
    def test_mount_removed_unknown_catalog_and_restart_gaps(self):
        clock=[AT,100.];raw=[self.first];node=replace(self.node,agent_url=None,read_resources=False)
        r=LiveRuntime(LiveConfig((node,),admin_token=ADMIN),lambda *a,**k:raw[0],lambda:clock[0],lambda:clock[1]);r.poll_once()
        clock[0]+=10;clock[1]+=10;raw[0]=dict(self.second,nfs=[],nfs_catalog_status='unavailable');r.poll_once();m=r.node('pi01')['nfs'][0];self.assertEqual(m['state'],'unknown');self.assertIsNone(m['metrics']['nfs.read.payload_rate']['value'])
        clock[0]+=10;clock[1]+=10;raw[0]=dict(self.second,nfs=[],nfs_catalog_status='available',observed_at=clock[0],monotonic_seconds=clock[1],heartbeat={'sampled_at':clock[0],'status':'ok'});r.poll_once();m=r.node('pi01')['nfs'][0];self.assertEqual(m['state'],'not_observed');self.assertIsNone(m['metrics']['nfs.read.payload_rate']['value'])
        fresh=LiveRuntime(r.config);self.assertEqual(fresh.history('pi01','node.cpu.utilization')['items'],[])
    def test_primary_agent_only_does_not_claim_sidecar_metrics(self):
        node=replace(self.node,sidecar_url=None);clock=[AT,100.]
        r=LiveRuntime(LiveConfig((node,),admin_token=ADMIN),lambda *a,**k:agent_data(),lambda:clock[0],lambda:clock[1]);r.poll_once()
        self.assertEqual(r.node('pi01')['primary_source'],'agent_resources');self.assertIsNone(r.node('pi01')['metrics']['node.swap.used']['value'])
    def test_bounds_and_unexpected_source_failure_do_not_kill_polling(self):
        r=LiveRuntime(LiveConfig((self.node,),admin_token=ADMIN),lambda *a,**k:(_ for _ in ()).throw(RuntimeError('private_token_data')))
        self.assertTrue(r.poll_once());self.assertNotIn('private_token_data',json.dumps(r.node('pi01')))
        self.assertEqual(r.node('pi01')['status'],'unavailable');self.assertEqual(r.histories[('x','x','','x')].maxlen,120)


class LiveConfigApiTests(unittest.TestCase):
    def setUp(self):
        (ROOT/'var/tests').mkdir(parents=True,exist_ok=True);self.tmp=tempfile.TemporaryDirectory(dir=ROOT/'var/tests');self.addCleanup(self.tmp.cleanup);self.dir=Path(self.tmp.name)
        self.config=self.dir/'sources.json';self.value={'schema_version':1,'admin_token_env':'TEST_MONITOR_ADMIN','student_token_env':'TEST_MONITOR_STUDENT','nodes':[{'id':'pi01','agent_url':'http://127.0.0.1:5000','read_resources':True}]}
        self.config.write_text(json.dumps(self.value));self.values={'TESTING':True,'MONITORING_MODE':'live','MONITORING_DATABASE':self.dir/'live.sqlite3','MONITORING_SOURCES':self.config,'TEST_MONITOR_ADMIN':ADMIN,'TEST_MONITOR_STUDENT':STUDENT}
    def app(self,**overrides):return create_app(dict(self.values,**overrides))
    def test_configuration_bounds_private_tokens_and_demo_ignore(self):
        config=load_live(self.values,ROOT,'live');self.assertEqual(config.nodes[0].id,'pi01');self.assertNotIn(ADMIN,repr(config));self.assertEqual(load_live(dict(self.values,MONITORING_SOURCES='/invalid'),ROOT,'demo').nodes,())
        for url in ('http://example.com:5000','http://127.0.0.1:5000/jobs','http://user:pass@127.0.0.1:5000','http://127.0.0.1:5000?url=evil','file:///etc/passwd','http://0.0.0.0:5000'):
            with self.subTest(url=url),self.assertRaises(ValueError):endpoint(url)
        for key,value in [('interval_seconds',1),('timeout_seconds',100),('stale_after_seconds',1),('nodes',[self.value['nodes'][0]]*2),('unknown',True)]:
            self.config.write_text(json.dumps(dict(self.value,**{key:value})))
            with self.assertRaises(ValueError):load_live(self.values,ROOT,'live')
    def test_factory_no_network_and_actual_role_boundaries(self):
        with patch('socket.socket.connect',side_effect=AssertionError('No auto-poll in factory/API')):
            app=self.app();c=app.test_client();prefix='/api/monitoring/v1/live'
            self.assertEqual(c.get(prefix+'/nodes').status_code,401)
            student={'Authorization':'Bearer '+STUDENT};admin={'Authorization':'Bearer '+ADMIN}
            self.assertEqual(c.get(prefix+'/overview',headers=student).status_code,200)
            for path in ('/nodes','/nodes/pi01','/nfs','/history?node_id=pi01&metric=node.cpu.utilization','/collectors'):self.assertEqual(c.get(prefix+path,headers=student).status_code,403)
            self.assertEqual(c.get(prefix+'/session',headers=admin).json['data']['role'],'admin')
            self.assertNotIn('metrics',c.get(prefix+'/overview',headers=student).text)
            self.assertEqual(c.get(prefix+'/nodes',headers=admin).status_code,200)
            self.assertNotIn('127.0.0.1',c.get(prefix+'/nodes',headers=admin).text)
            self.assertEqual(c.post(prefix+'/nodes',headers=admin).status_code,405)
    def test_demo_cookie_cannot_authorize_hybrid_live_and_live_has_no_simulation(self):
        app=self.app(MONITORING_MODE='hybrid',MONITORING_DATABASE=self.dir/'hybrid.sqlite3');c=app.test_client();session=c.get('/api/monitoring/v1/auth/session').json['data'];self.assertEqual(session['principal']['role'],'student')
        self.assertEqual(c.get('/api/monitoring/v1/overview').status_code,200);self.assertEqual(c.get('/api/monitoring/v1/live/overview').status_code,401)
        self.assertEqual(c.post('/api/monitoring/v1/admin/recovery/demo-actions',json={}).status_code,403)
        live=self.app().test_client();self.assertEqual(live.get('/api/monitoring/v1/overview').status_code,503)
    def test_demo_mode_ignores_live_config_and_disables_every_live_api(self):
        app=self.app(MONITORING_MODE='demo',MONITORING_DATABASE=self.dir/'demo.sqlite3');c=app.test_client();self.assertFalse(app.extensions['live_runtime'].enabled)
        with patch('socket.socket.connect',side_effect=AssertionError('No live in demo')):
            for route in ('/session','/overview','/nodes','/nfs','/collectors','/history?node_id=pi01&metric=node.cpu.utilization'):
                self.assertEqual(c.get('/api/monitoring/v1/live'+route,headers={'Authorization':'Bearer '+ADMIN}).status_code,503)
    def test_token_helper_private_create_no_overwrite_and_path_guard(self):
        token_path=self.dir/'private.token';script=ROOT/'scripts/create_live_token.py'
        env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1')
        first=subprocess.run([sys.executable,str(script),str(token_path)],cwd=ROOT,env=env,capture_output=True,text=True,timeout=3)
        self.assertEqual(first.returncode,0,first.stderr);self.assertEqual(token_path.stat().st_mode&0o777,0o600)
        contents=token_path.read_bytes();self.assertGreaterEqual(len(contents.strip()),32);self.assertNotIn(contents.decode().strip(),first.stdout)
        duplicate=subprocess.run([sys.executable,str(script),str(token_path)],cwd=ROOT,env=env,capture_output=True,text=True,timeout=3)
        self.assertNotEqual(duplicate.returncode,0);self.assertEqual(token_path.read_bytes(),contents)
        forbidden=ROOT/'docs/no-phase08-token-created.token'
        escaped=subprocess.run([sys.executable,str(script),str(forbidden)],cwd=ROOT,env=env,capture_output=True,text=True,timeout=3)
        self.assertNotEqual(escaped.returncode,0);self.assertFalse(forbidden.exists())
    def test_history_query_bounds_and_no_db_or_transport_on_reads(self):
        app=self.app();c=app.test_client();h={'Authorization':'Bearer '+ADMIN}
        with patch('socket.socket.connect',side_effect=AssertionError('Read cache only')),patch('sqlite3.connect',side_effect=AssertionError('No telemetry DB')):
            for path in ('/overview','/nodes','/nodes/pi01','/nfs','/collectors','/history?node_id=pi01&metric=node.cpu.utilization'):
                self.assertEqual(c.get('/api/monitoring/v1/live'+path,headers=h).status_code,200)
            for query in ('node_id=pi99&metric=node.cpu.utilization','node_id=pi01&metric=secret','node_id=pi01&metric=nfs.rpc.rtt','node_id=pi01&metric=node.cpu.utilization&limit=9999','node_id=pi01&metric=node.cpu.utilization&node_id=pi02'):
                self.assertEqual(c.get('/api/monitoring/v1/live/history?'+query,headers=h).status_code,400)


@contextmanager
def http_server(handler):
    server=ThreadingHTTPServer(('127.0.0.1',0),handler);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    try:yield server,f'http://127.0.0.1:{server.server_port}'
    finally:server.shutdown();server.server_close();thread.join(timeout=2)


class LoopbackTransportTests(unittest.TestCase):
    def test_fixed_get_paths_redirect_size_json_and_proxy_refusal(self):
        class Handler(BaseHTTPRequestHandler):
            mode='valid';calls=[]
            def log_message(self,*args):pass
            def do_GET(self):
                self.calls.append(self.path)
                if self.mode=='redirect':self.send_response(302);self.send_header('Location','http://127.0.0.1:1/jobs/start');self.end_headers();return
                self.send_response(200);self.send_header('Content-Type','application/json')
                if self.mode=='large':self.send_header('Content-Length',str(LIMIT+1))
                self.end_headers()
                if self.mode!='large':self.wfile.write(b'{"x":1,"x":2}' if self.mode=='bad' else b'{"ok":true}')
        with http_server(Handler) as (_,url),patch.dict('os.environ',{'http_proxy':'http://127.0.0.1:1','https_proxy':'http://127.0.0.1:1'}):
            self.assertEqual(get_json(url,'/health'),{'ok':True})
            for mode in ('redirect','large','bad'):
                Handler.mode=mode
                with self.assertRaises(SourceError):get_json(url,'/health')
            with self.assertRaises(SourceError):get_json(url,'/jobs/start')
            self.assertEqual(Handler.calls,['/health']*4)
    def test_foreground_live_and_hybrid_startup_actual_http_with_fixture_agent(self):
        # A loopback wire fixture, NOT a claim of real Pi measurements.
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*args):pass
            def do_GET(self):
                data=dict(agent_data(),timestamp=time.time()) if self.path=='/resources' else {'node':'pi01','status':'ONLINE'}
                body=json.dumps(data).encode();self.send_response(200);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
        (ROOT/'var/tests').mkdir(parents=True,exist_ok=True)
        with http_server(Handler) as (_,agent_url),tempfile.TemporaryDirectory(dir=ROOT/'var/tests') as directory:
            for mode in ('live','hybrid'):
                with socket.socket() as probe:probe.bind(('127.0.0.1',0));port=probe.getsockname()[1]
                sources=Path(directory)/'sources.json';sources.write_text(json.dumps({'schema_version':1,'admin_token_env':'TEST_LIVE_ADMIN','nodes':[{'id':'pi01','agent_url':agent_url,'read_resources':True}]}))
                env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',PYTHONPATH=str(ROOT/'backend'),MONITORING_MODE=mode,MONITORING_BIND='127.0.0.1',MONITORING_PORT=str(port),MONITORING_DATABASE=str(Path(directory)/(mode+'.sqlite3')),MONITORING_SOURCES=str(sources),TEST_LIVE_ADMIN=ADMIN)
                log=open(Path(directory)/(mode+'.log'),'w+')
                process=subprocess.Popen([str(ROOT/'.venv/bin/python'),'-m','monitoring'],cwd=ROOT,env=env,stdout=log,stderr=log)
                try:
                    deadline=time.monotonic()+8;summary=None
                    while time.monotonic()<deadline:
                        if process.poll() is not None:break
                        try:
                            with urlopen(Request(f'http://127.0.0.1:{port}/api/monitoring/v1/live/overview',headers={'Authorization':'Bearer '+ADMIN}),timeout=.5) as response:summary=json.load(response)['data']
                            if summary['primary_fresh_workers']==1:break
                        except OSError:pass
                        time.sleep(.05)
                    log.seek(0);self.assertIsNotNone(summary,log.read());self.assertEqual(summary['primary_fresh_workers'],1);self.assertEqual(summary['cpu']['value'],25);self.assertTrue(summary['poller_running'])
                    with urlopen(f'http://127.0.0.1:{port}/live',timeout=2) as response:self.assertIn(b'<div id="root"></div>',response.read())
                    with urlopen(Request(f'http://127.0.0.1:{port}/api/monitoring/v1/live/nfs',headers={'Authorization':'Bearer '+ADMIN}),timeout=2) as response:self.assertFalse(json.load(response)['data']['server_metrics_available'])
                finally:
                    if process.poll() is None:process.terminate();process.wait(timeout=5)
                    log.close()

    def test_sidecar_auth_read_only_cached_snapshot(self):
        from urllib.request import Request,urlopen
        from urllib.error import HTTPError
        sample,values,clock=sampler();cache=SnapshotCache(sample);cache.sample();server=make_server('127.0.0.1',0,SIDECAR,cache);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            url=f'http://127.0.0.1:{server.server_port}'
            with self.assertRaises(SourceError):get_json(url,'/v1/snapshot')
            before=copy.deepcopy(sample.previous)
            self.assertEqual(get_json(url,'/v1/snapshot',token=SIDECAR)['node_id'],'pi01');self.assertEqual(sample.previous,before)
            with self.assertRaises(HTTPError) as caught:urlopen(Request(url+'/v1/snapshot',method='POST',data=b'{}',headers={'Authorization':'Bearer '+SIDECAR}),timeout=2)
            self.assertEqual(caught.exception.code,405)
        finally:server.shutdown();server.server_close();thread.join(timeout=2)


if __name__=='__main__':unittest.main()
