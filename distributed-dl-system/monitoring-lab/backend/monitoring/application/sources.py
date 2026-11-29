"""Sealed local snapshot reads; SQLite never opens a source filesystem path."""
from contextlib import contextmanager
import hashlib
import json
import math
import os
from pathlib import Path
import re
import sqlite3
import stat
import time

MAX_DB=32*1024*1024
MAX_JSON=1024*1024
TABLES={'jobs','job_attempts','job_ranks','distributed_attempts','recovery_events','hybrid_checkpoint_publications','hybrid_checkpoint_heads',
        'hybrid_checkpoint_migrations','hybrid_schema_migrations','cache_registry_migrations','storage_artifacts','storage_manifests',
        'storage_manifest_entries','storage_datasets','storage_dataset_versions','storage_dataset_readers','storage_job_inputs',
        'cache_registry_workers','cache_registry_identities','cache_registry_sessions','cache_registry_entries','cache_registry_events'}


class SourceUnavailable(Exception):
    def __init__(self,code='SOURCE_UNAVAILABLE'):self.code=code;super().__init__(code)


def finite(value):return type(value) in (int,float) and 0<=value<=253402300799 and (type(value) is int or math.isfinite(value))


def strict_json(raw):
    def unique(pairs):
        result={}
        for key,value in pairs:
            if key in result:raise ValueError('duplicate field')
            result[key]=value
        return result
    try:return json.loads(raw,object_pairs_hook=unique,parse_constant=lambda _:(_ for _ in ()).throw(ValueError('nonfinite')))
    except (ValueError,TypeError,UnicodeError,RecursionError):raise SourceUnavailable('INVALID_JSON') from None


def sealed_read(root,relative,limit):
    if not isinstance(relative,str) or len(relative)>512 or relative.startswith('/') or any(p in ('','.','..') for p in relative.split('/')):raise SourceUnavailable('UNSAFE_SOURCE_PATH')
    # Descriptor walk prevents symlink swaps and escaping via intermediate directories.
    fds=[]
    try:
        absolute=Path(root)
        for part in [absolute,*absolute.parents]:
            if part.is_symlink():raise SourceUnavailable('UNSAFE_SOURCE_PATH')
        current=os.open(root,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW);fds.append(current)
        parts=relative.split('/')
        for part in parts[:-1]:
            current=os.open(part,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=current);fds.append(current)
        fd=os.open(parts[-1],os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=current);fds.append(fd)
        before=os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_nlink!=1 or before.st_size>limit:raise SourceUnavailable('SOURCE_SIZE_OR_TYPE')
        raw=bytearray()
        while len(raw)<=limit:
            chunk=os.read(fd,min(65536,limit+1-len(raw)))
            if not chunk:break
            raw.extend(chunk)
        after=os.fstat(fd)
        signature=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
        if len(raw)>limit or len(raw)!=before.st_size or signature(before)!=signature(after):raise SourceUnavailable('SOURCE_CHANGED_DURING_READ')
        return bytes(raw)
    except (OSError,ValueError):raise SourceUnavailable('SOURCE_FILE_UNAVAILABLE') from None
    finally:
        for fd in reversed(fds):os.close(fd)


class Publication:
    def __init__(self,config,clock=time.time):
        self.config=config;self.now=clock()
        data=strict_json(sealed_read(config.root,config.publication,MAX_JSON))
        if type(data) is not dict or set(data)-{'schema_version','generation','published_at','sources','artifacts'} or type(data.get('schema_version')) is not int or data.get('schema_version')!=1 or not isinstance(data.get('generation'),str) or not re.fullmatch(r'[A-Za-z0-9_.-]{1,80}',data['generation']) or not finite(data.get('published_at')) or data['published_at']>self.now+5:raise SourceUnavailable('INVALID_PUBLICATION')
        if type(data.get('sources')) is not dict or set(data['sources'])-{'jobs','registry'}:raise SourceUnavailable('INVALID_PUBLICATION')
        self.data=data;self.generation=data['generation'];self.descriptors={};self.artifacts=data.get('artifacts',[])
        if not isinstance(self.artifacts,list) or len(self.artifacts)>1000:raise SourceUnavailable('ARTIFACT_CATALOG_LIMIT')
    def descriptor(self,kind):
        value=self.data['sources'].get(kind)
        if value is None:raise SourceUnavailable('SOURCE_NOT_CONFIGURED')
        self.validate_descriptor(value)
        if set(value)-{'path','sha256','captured_at','format','controller_epoch'} or value.get('format')!='sqlite-rollback-image':raise SourceUnavailable('UNSUPPORTED_SOURCE_FORMAT')
        return value
    def validate_descriptor(self,value):
        if type(value) is not dict or not isinstance(value.get('sha256'),str) or not re.fullmatch('[0-9a-f]{64}',value['sha256']) or not finite(value.get('captured_at')) or value['captured_at']>self.data['published_at'] or value['captured_at']>self.now+5:raise SourceUnavailable('INVALID_SOURCE_DESCRIPTOR')
    def read(self,value,limit):
        self.validate_descriptor(value)
        raw=sealed_read(self.config.root,value.get('path'),limit)
        if hashlib.sha256(raw).hexdigest()!=value['sha256']:raise SourceUnavailable('SOURCE_HASH_MISMATCH')
        return raw
    def metadata(self,kind):
        value=self.descriptor(kind);age=max(0,self.now-value['captured_at'])
        return dict(id=kind,generation=self.generation,captured_at=value['captured_at'],age_seconds=age,status='STALE' if age>self.config.max_age_seconds else 'AVAILABLE',origin='actual',observation='operator_snapshot')
    @contextmanager
    def database(self,kind):
        descriptor=self.descriptor(kind)
        raw=self.read(descriptor,MAX_DB)
        if len(raw)<100 or raw[:16]!=b'SQLite format 3\0' or raw[18:20]!=b'\x01\x01':raise SourceUnavailable('COHERENT_ROLLBACK_IMAGE_REQUIRED')
        # Serialized bytes are the entire approved DB image, never a WAL main-file copy.
        db=sqlite3.connect(':memory:');db.row_factory=sqlite3.Row
        try:
            db.deserialize(raw)
            db.enable_load_extension(False)
            db.execute('PRAGMA temp_store=MEMORY');db.execute('PRAGMA trusted_schema=OFF');db.execute('PRAGMA query_only=ON')
            db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH,4*1024*1024);db.setlimit(sqlite3.SQLITE_LIMIT_SQL_LENGTH,16384)
            deadline=time.monotonic()+1
            db.set_progress_handler(lambda:int(time.monotonic()>deadline),1000)
            schema=db.execute("SELECT name,type,sql FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'").fetchall()
            if any(row['type']=='view' or row['sql'] and 'CREATE VIRTUAL TABLE' in row['sql'].upper() for row in schema):raise SourceUnavailable('UNSUPPORTED_SOURCE_SCHEMA')
            present={row['name'] for row in schema if row['type']=='table'}
            def authorize(action,arg1,arg2,database,trigger):
                if action==sqlite3.SQLITE_SELECT:return sqlite3.SQLITE_OK
                if action==sqlite3.SQLITE_READ:return sqlite3.SQLITE_OK if arg1 in TABLES else sqlite3.SQLITE_DENY
                if action==sqlite3.SQLITE_FUNCTION:return sqlite3.SQLITE_OK if arg2 in {'length','typeof','coalesce','count','sum','min','max'} else sqlite3.SQLITE_DENY
                return sqlite3.SQLITE_DENY
            # Read schema once before denying PRAGMA and all schema/mutation operations.
            columns={name:{r['name'] for r in db.execute('PRAGMA table_info("'+name+'")')} for name in sorted(present&TABLES)}
            db.set_authorizer(authorize)
            yield ReadDatabase(db,columns)
        except sqlite3.Error:raise SourceUnavailable('DATABASE_UNAVAILABLE_OR_UNSUPPORTED') from None
        finally:db.close()


class ReadDatabase:
    def __init__(self,db,columns):self.db=db;self.columns=columns
    def has(self,table,required):return table in self.columns and set(required)<=self.columns[table]
    def rows(self,table,fields,where='',args=(),order='',limit=200):
        if table not in TABLES or any(field not in TABLES_FIELDS[table] for field in fields):raise SourceUnavailable('UNSUPPORTED_PROJECTION')
        if table not in self.columns:return None
        projection=','.join(('"'+field+'"') if field in self.columns[table] else 'NULL AS "'+field+'"' for field in fields)
        # Tables/fields/order/where are source-code constants; no caller SQL accepted.
        sql='SELECT '+projection+' FROM "'+table+'"'+(' WHERE '+where if where else '')+(' ORDER BY '+order if order else '')+' LIMIT ?'
        return [dict(row) for row in self.db.execute(sql,(*args,limit))]

TABLES_FIELDS={
 'jobs':{'job_id','owner','status','job_type','node_id','created_at','scheduled_at','started_at','finished_at','updated_at','retry_count','max_retries','return_code','job_config','checkpoint_updated_at','checkpoint_size_bytes','queue_reason'},
 'job_attempts':{'attempt_id','job_id','attempt_number','node_id','status','started_at','finished_at','return_code'},
 'job_ranks':{'job_id','retry_count','rank','node_id','status','started_at'},
 'recovery_events':{'id','job_id','event_type','node_id','event_time','details_json'},
 'hybrid_checkpoint_publications':{'publication_id','job_id','owner','retry_count','attempt_id','worker_id','kind','sha256','size_bytes','phase','metadata_json','global_step','completed','created_at_ns','updated_at_ns'},
 'hybrid_checkpoint_heads':{'job_id','publication_id','revision'},
 'storage_datasets':{'dataset_id','owner','head_version'},'storage_dataset_versions':{'dataset_id','version','manifest_sha256'},
 'storage_manifests':{'sha256','kind','canonical'},'storage_manifest_entries':{'manifest_sha256','path','type','artifact_sha256','size_bytes'},'storage_artifacts':{'sha256','size_bytes'},
 'cache_registry_workers':{'worker_id','auth_principal','auth_state','enabled','last_seen_ns'},
 'cache_registry_identities':{'cache_id','worker_id','epoch_high_water','retired'},
 'cache_registry_sessions':{'session_id','worker_id','cache_id','cache_epoch','controller_epoch','auth_principal','authenticated_at_ns','state','last_sequence','has_full_snapshot','inventory_updated_at_ns','fresh_until_ns','last_seen_ns','created_at_ns'},
 'cache_registry_entries':{'session_id','worker_id','cache_id','cache_epoch','sha256','size_bytes','state','verified_bytes','inventory_sequence','last_verified_at_ns','updated_at_ns'},
 'cache_registry_events':{'session_id','worker_id','sequence','kind','received_at_ns'},
}
