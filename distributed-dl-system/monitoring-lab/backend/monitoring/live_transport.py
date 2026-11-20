"""Bounded fixed-path GET transport; no redirect/proxy/command support."""
from http.client import HTTPException
import json
import time
from urllib.error import HTTPError,URLError
from urllib.request import Request,build_opener,ProxyHandler,HTTPRedirectHandler
from .live_config import endpoint

LIMIT=512*1024
PATHS={'/health','/resources','/v1/snapshot'}


class SourceError(Exception):pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None


def get_json(base,path,*,token='',timeout=2):
    if path not in PATHS:raise SourceError('endpoint_not_allowlisted')
    endpoint(base)
    headers={'Accept':'application/json','User-Agent':'MonitoringLab/8'}
    if token:headers['Authorization']='Bearer '+token
    request=Request(base+path,headers=headers,method='GET')
    opener=build_opener(ProxyHandler({}),NoRedirect());deadline=time.monotonic()+timeout
    try:
        with opener.open(request,timeout=timeout) as response:
            if response.status!=200:raise SourceError('upstream_http_error')
            if response.headers.get_content_type()!='application/json':raise SourceError('unsupported_content_type')
            length=response.headers.get('Content-Length')
            if length is not None and (not length.isdigit() or int(length)>LIMIT):raise SourceError('response_too_large')
            chunks=[];size=0
            # read1 returns at most one socket read. Each call has timeout; absolute
            # loop deadline bounds trickle responses to <=roughly2*timeout, no retries.
            while True:
                if time.monotonic()>deadline:raise SourceError('deadline_exceeded')
                chunk=response.read1(min(16384,LIMIT+1-size))
                if not chunk:break
                size+=len(chunk)
                if size>LIMIT:raise SourceError('response_too_large')
                chunks.append(chunk)
            def unique(pairs):
                value={}
                for key,item in pairs:
                    if key in value:raise ValueError('duplicate field')
                    value[key]=item
                return value
            value=json.loads(b''.join(chunks).decode('utf-8'),object_pairs_hook=unique,parse_constant=lambda _:(_ for _ in ()).throw(ValueError('nonfinite')))
            if type(value) is not dict:raise ValueError('object required')
            return value
    except HTTPError as error:
        error.close()
        raise SourceError('authentication_failed' if error.code in (401,403) else 'redirect_rejected' if 300<=error.code<400 else 'upstream_http_error') from None
    except (OSError,URLError,HTTPException):raise SourceError('connection_failed_or_timed_out') from None
    except (ValueError,UnicodeError,RecursionError):raise SourceError('invalid_json_schema') from None
