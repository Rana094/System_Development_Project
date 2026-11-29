#!/usr/bin/env python3
"""Optional cached read-only sidecar. No install/reboot/mount/command endpoints."""
import argparse
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import ipaddress
import json
from pathlib import Path
import secrets
import stat
import threading
import time
try:
    from .linux_metrics import LinuxSampler
except ImportError:
    from linux_metrics import LinuxSampler


class SnapshotCache:
    def __init__(self,sampler,interval=10):
        self.sampler=sampler;self.interval=interval;self.lock=threading.Lock();self.stop_event=threading.Event();self.value=None
    def sample(self):
        value=self.sampler.sample()
        with self.lock:self.value=value
        return value
    def run(self):
        while not self.stop_event.wait(self.interval):
            try:self.sample()
            except Exception:
                # Keep last sample with its old capture time, never manufacture health.
                pass


def make_server(bind,port,token,cache):
    if not 32<=len(token)<=256 or not token.isascii() or any(not 33<=ord(c)<=126 for c in token):raise ValueError('Use a private32–256character ASCII token')
    class Handler(BaseHTTPRequestHandler):
        protocol_version='HTTP/1.0'
        def setup(self):super().setup();self.connection.settimeout(3)
        def log_message(self,*args):pass  # Never log Authorization or query data.
        def send(self,status,value):
            body=json.dumps(value,allow_nan=False).encode();self.send_response(status)
            self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(body)))
            self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.end_headers();self.wfile.write(body)
        def do_GET(self):
            if not secrets.compare_digest(self.headers.get('Authorization','').encode(),('Bearer '+token).encode()):return self.send(401,{'error':'unauthorized'})
            if self.path!='/v1/snapshot':return self.send(404,{'error':'not_found'})
            with cache.lock:value=cache.value
            if value is None:return self.send(503,{'error':'sample_not_ready'})
            return self.send(200,value)
        def forbidden(self):self.send(405,{'error':'read_only'})
        do_POST=do_PUT=do_DELETE=do_PATCH=do_HEAD=do_OPTIONS=forbidden
    class BoundedServer(ThreadingHTTPServer):
        daemon_threads=True
        request_queue_size=4
        slots=threading.BoundedSemaphore(4)
        def process_request(self,request,address):
            if not self.slots.acquire(blocking=False):request.close();return
            try:super().process_request(request,address)
            except BaseException:self.slots.release();raise
        def process_request_thread(self,request,address):
            try:super().process_request_thread(request,address)
            finally:self.slots.release()
    server=BoundedServer((bind,port),Handler)
    return server


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--node-id',required=True);parser.add_argument('--bind',default='127.0.0.1');parser.add_argument('--port',type=int,default=8092)
    parser.add_argument('--interval',type=float,default=10);parser.add_argument('--token-file',type=Path);parser.add_argument('--once',action='store_true')
    args=parser.parse_args()
    if not 5<=args.interval<=60 or not 1<=args.port<=65535:parser.error('Interval5–60seconds; port1–65535')
    try:
        address=ipaddress.ip_address(args.bind)
        if address.is_unspecified or address.is_multicast:raise ValueError
    except ValueError:parser.error('Bind must be an explicit unicast IP address; wildcard exposure is disabled')
    sampler=LinuxSampler(args.node_id)
    if args.once:print(json.dumps(sampler.sample(),allow_nan=False));return
    if args.token_file is None:parser.error('--token-file required to serve')
    info=args.token_file.stat()
    if args.token_file.is_symlink() or not stat.S_ISREG(info.st_mode) or info.st_mode&0o077 or info.st_size>1024:parser.error('Token file must be a private regular file(mode0600), at most1KiB')
    token=args.token_file.read_text().strip();cache=SnapshotCache(sampler,args.interval);cache.sample()
    server=make_server(args.bind,args.port,token,cache)
    thread=threading.Thread(target=cache.run,name='sidecar-sampler',daemon=True);thread.start()
    print(f'Read-only sidecar: http://{args.bind}:{args.port}/v1/snapshot',flush=True)
    try:server.serve_forever(poll_interval=.5)
    except KeyboardInterrupt:pass
    finally:cache.stop_event.set();server.server_close();thread.join(timeout=3)


if __name__=='__main__':main()
