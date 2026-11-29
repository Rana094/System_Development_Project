#!/usr/bin/env python3
"""Local-only measurements; own loopback children/DBs, never original sources or Pis."""
from datetime import datetime,timezone
from http.cookiejar import CookieJar
from pathlib import Path
from urllib.request import build_opener,ProxyHandler,HTTPCookieProcessor,Request
from urllib.parse import urlencode
import importlib.metadata
import json
import os
import platform
import secrets
import socket
import sqlite3
import statistics
import subprocess
import sys
import time
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from sidecar.linux_metrics import LinuxSampler


def process_stats(pid):
    values=(Path('/proc')/str(pid)/'stat').read_text().rpartition(') ')[2].split()
    return dict(cpu_seconds=(int(values[11])+int(values[12]))/os.sysconf('SC_CLK_TCK'),rss_bytes=int(values[21])*os.sysconf('SC_PAGE_SIZE'))


def summary(values):
    ordered=sorted(values)
    return dict(n=len(values),median_ms=statistics.median(values),p95_ms=ordered[min(len(values)-1,int(len(values)*.95))],max_ms=max(values))


def main():
    target=ROOT/'var/phase-10/performance';target.mkdir(parents=True,exist_ok=True)
    run=target/str(time.time_ns());run.mkdir()  # Never reuse a user's measurement DB.
    results=dict(measured_at=datetime.now(timezone.utc).isoformat(),scope='Local laptop owned processes/fixtures; not Pi/production evidence',host=dict(platform=platform.platform(),logical_cpus=os.cpu_count()),versions={name:importlib.metadata.version(name) for name in ('Flask','Werkzeug','waitress','python-dotenv')},modes={})
    for mode in ('demo','live','hybrid'):
        admin=secrets.token_urlsafe(36);profile=run/(mode+'-sources.json')
        profile.write_text(json.dumps(dict(schema_version=1,admin_token_env='PHASE10_BENCH_TOKEN',nodes=[dict(id=node,agent_url='http://127.0.0.1:'+str(port),read_resources=True) for node,port in zip(('pi01','pi02','pi03'),(1,2,3))])))
        dbpath=run/(mode+'.sqlite3')
        with socket.socket() as probe:probe.bind(('127.0.0.1',0));port=probe.getsockname()[1]
        env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1','MONITORING_MODE':mode,'MONITORING_BIND':'127.0.0.1','MONITORING_PORT':str(port),'MONITORING_DATABASE':str(dbpath),'MONITORING_SOURCES':str(profile),'MONITORING_APPLICATION_SOURCES':'','PHASE10_BENCH_TOKEN':admin}
        opener=build_opener(ProxyHandler({}),HTTPCookieProcessor(CookieJar()));base=f'http://127.0.0.1:{port}/api/monitoring/v1'
        def read(path,body=None,encoding=None):
            headers={'Authorization':'Bearer '+admin}
            if encoding:headers['Accept-Encoding']=encoding
            if body is not None:headers.update({'Content-Type':'application/json','X-CSRF-Token':csrf})
            with opener.open(Request(base+path,data=json.dumps(body).encode() if body is not None else None,headers=headers),timeout=8) as response:return response.read()
        with (run/(mode+'.log')).open('w+') as log:
            process=subprocess.Popen([str(ROOT/'start_monitoring.sh')],cwd=ROOT,env=env,stdout=log,stderr=log)
            try:
                deadline=time.monotonic()+8
                while time.monotonic()<deadline:
                    try:read('/health');break
                    except OSError:
                        if process.poll() is not None:raise RuntimeError('Owned monitor failed to start')
                        time.sleep(.05)
                else:raise RuntimeError('Owned monitor startup timed out')
                time.sleep(1.5)  # Exclude initial poll/startup from the short idle observation.
                first=process_stats(process.pid);started=time.monotonic();time.sleep(3);last=process_stats(process.pid)
                result=dict(idle_cpu_one_core_percent=100*(last['cpu_seconds']-first['cpu_seconds'])/(time.monotonic()-started),rss_bytes=last['rss_bytes'],polling='disabled' if mode=='demo' else '3unavailable loopback sources, backoff enabled',api={})
                if mode=='demo':
                    csrf=json.loads(read('/auth/session'))['data']['csrf'];read('/auth/login',{'identity':'demo-admin'})
                    at=json.loads(read('/admin/nfs'))['data']['snapshot_at'];end=datetime.fromisoformat(at.replace('Z','+00:00')).timestamp()
                    query=urlencode({'from':datetime.fromtimestamp(end-86400,timezone.utc).isoformat(),'to':at,'step_seconds':300})
                    paths=['/overview','/admin/nfs','/admin/nfs/history?'+query,'/admin/cache','/jobs/demo-job-101','/admin/alerts','/reports/cluster/export?format=json']
                else:paths=['/live/overview','/live/nodes/pi01','/live/nfs','/live/collectors']
                active_start=process_stats(process.pid);active_at=time.monotonic()
                for path in paths:
                    elapsed=[];sizes=[]
                    for _ in range(8):
                        begin=time.perf_counter();raw=read(path);elapsed.append((time.perf_counter()-begin)*1000);sizes.append(len(raw));json.loads(raw)
                    result['api'][path.split('?')[0]]=dict(summary(elapsed),max_response_bytes=max(sizes))
                    if '/history?' in path:
                        import gzip
                        begin=time.perf_counter();compressed=read(path,encoding='gzip');decoded=gzip.decompress(compressed);json.loads(decoded)
                        result['api'][path.split('?')[0]]['gzip']=dict(wire_bytes=len(compressed),decoded_bytes=len(decoded),elapsed_ms=(time.perf_counter()-begin)*1000)
                active_end=process_stats(process.pid);result['sequential_read_load_cpu_one_core_percent']=100*(active_end['cpu_seconds']-active_start['cpu_seconds'])/(time.monotonic()-active_at)
                result['rss_after_reads_bytes']=active_end['rss_bytes'];result['database_bytes']=dbpath.stat().st_size
                connection=sqlite3.connect(dbpath.as_uri()+'?mode=ro',uri=True)
                try:result['persistent_rows']={name:connection.execute('SELECT COUNT(*) FROM '+name).fetchone()[0] for name in ('experiments','alerts','alert_events','demo_actions')}
                finally:connection.close()
                results['modes'][mode]=result
            finally:
                if process.poll() is None:process.terminate();process.wait(timeout=5)
    sampler=LinuxSampler('phase10-local-benchmark');wall=[];cpu_begin=time.process_time()
    for _ in range(10):
        started=time.perf_counter();sample=sampler.sample();wall.append((time.perf_counter()-started)*1000)
    results['local_sampler']=dict(summary(wall),cpu_ms_per_sample=(time.process_time()-cpu_begin)*1000/10,scope='Local host only, rapid calls; Pi overhead NOT RUN',sample_bytes=len(json.dumps(sample).encode()),nfs_mount_count=len(sample['nfs']))
    results['retention']=dict(live_history='120points/key volatile memory; no restart backfill',persistent='experiments/alerts/simulator records indefinite, no automatic pruning',actual_pi_overhead='NOT_RUN; no collector installed')
    (run/'results.json').write_text(json.dumps(results,indent=2));(target/'latest.json').write_text(json.dumps(results,indent=2));print(json.dumps(results,indent=2))

if __name__=='__main__':main()
