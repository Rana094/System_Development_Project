"""Owner-scoped immutable whole-file registry evidence. No inventory reconciliation."""
import hashlib
import json
from .sources import SourceUnavailable,strict_json
from .values import metric,numeric,digest,text

WORKERS=('pi01','pi02','pi03')


class DatasetCacheAdapter:
    def __init__(self,publication):self.publication=publication
    def snapshot(self,owner,dataset_id=None):
        source=self.publication.metadata('registry')
        if source['status']!='AVAILABLE':return dict(source=source,status='STALE',items=[])
        with self.publication.database('registry') as db:
            if not db.has('storage_datasets',{'dataset_id','owner','head_version'}):raise SourceUnavailable('DATASET_SCHEMA_UNAVAILABLE')
            where='owner=?'+(' AND dataset_id=?' if dataset_id else '')
            datasets=db.rows('storage_datasets',('dataset_id','head_version'),where,(owner,dataset_id) if dataset_id else (owner,),order='dataset_id',limit=51)
            if len(datasets)>50:raise SourceUnavailable('DATASET_QUERY_LIMIT')
            if dataset_id and not datasets:return None
            items=[self.dataset(db,owner,row,source) for row in datasets]
            return dict(status='AVAILABLE',source=source,items=items,owner_scope='owned_datasets_only',
                        note='Recorded application cache evidence only; no eligibility evaluation or Linux FS-Cache/NFS layer sum.',
                        hit_counts=metric(reason='Registry records bytes, not lookup hit/miss events.'),miss_counts=metric(),hit_ratio=metric(unit='percent'))
    def dataset(self,db,owner,row,source):
        identity=text(row['dataset_id'],128);version=row['head_version'] if numeric(row['head_version'],integer=True) else None
        if identity is None:raise SourceUnavailable('INVALID_DATASET_ID')
        base=dict(id=identity,version=version,origin='actual',layer='application_cache',source=source,
            status='PARTIAL_RECORD',required_bytes=None,unique_files=None,workers=[],files=[],
            chunk_coverage=metric(unit='bytes',reason='Inspected registry/manifests have no trusted chunk digest/range map.'),eviction_history=metric(reason='CACHE_REMOVED records membership change, not an eviction reason/object history.'))
        if not numeric(version,integer=True) or version<1 or not db.has('storage_dataset_versions',{'dataset_id','version','manifest_sha256'}) or not db.has('storage_manifests',{'sha256','kind','canonical'}) or not db.has('storage_manifest_entries',{'manifest_sha256','path','type','artifact_sha256','size_bytes'}):return base
        versions=db.rows('storage_dataset_versions',('manifest_sha256',),'dataset_id=? AND version=?',(identity,version),limit=2)
        if len(versions)!=1 or not digest(versions[0]['manifest_sha256']):return base
        sha=versions[0]['manifest_sha256'];manifests=db.rows('storage_manifests',('kind','canonical'),'sha256=?',(sha,),limit=2)
        if len(manifests)!=1 or manifests[0]['kind']!='dataset-manifest':return base
        raw=manifests[0]['canonical']
        if not isinstance(raw,bytes) or len(raw)>4*1024*1024 or hashlib.sha256(raw).hexdigest()!=sha:return base
        try:manifest=strict_json(raw)
        except SourceUnavailable:return base
        if type(manifest) is not dict or manifest.get('schema_version')!=1 or manifest.get('kind')!='dataset-manifest' or manifest.get('dataset_id')!=identity or manifest.get('owner')!=owner or manifest.get('version')!=version or not isinstance(manifest.get('entries'),list) or len(manifest['entries'])>10000:return base
        canonical=(json.dumps(manifest,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False)+'\n').encode()
        if canonical!=raw:return base
        entries=db.rows('storage_manifest_entries',('path','type','artifact_sha256','size_bytes'),'manifest_sha256=?',(sha,),order='path',limit=10001)
        if len(entries)!=len(manifest['entries']):return base
        expected={};unique={}
        for entry in manifest['entries']:
            if type(entry) is not dict or not isinstance(entry.get('path'),str) or len(entry['path'])>1024 or entry['path'] in expected or entry['path'].startswith('/') or any(p in ('','.','..') for p in entry['path'].split('/')):return base
            if entry.get('type') not in ('file','directory'):return base
            if entry['type']=='file':
                if not digest(entry.get('sha256')) or not numeric(entry.get('size_bytes'),integer=True):return base
                if entry['sha256'] in unique and unique[entry['sha256']]!=entry['size_bytes']:return base
                unique[entry['sha256']]=entry['size_bytes']
            expected[entry['path']]=entry
        if any(not isinstance(e['path'],str) for e in entries) or len({e['path'] for e in entries})!=len(entries) or {e['path'] for e in entries}!=set(expected):return base
        for entry in entries:
            wanted=expected.get(entry['path'])
            if wanted is None or entry['type']!=wanted['type'] or entry['artifact_sha256']!=wanted.get('sha256') or entry['size_bytes']!=wanted.get('size_bytes'):return base
        # Registry artifact size binding must agree, not merely an untrusted JSON claim.
        if not db.has('storage_artifacts',{'sha256','size_bytes'}):return base
        for sha_file,size in unique.items():
            found=db.rows('storage_artifacts',('size_bytes',),'sha256=?',(sha_file,),limit=2)
            if len(found)!=1 or found[0]['size_bytes']!=size:return base
        total=sum(unique.values())
        if not numeric(total,integer=True):return base
        base.update(status='AVAILABLE',manifest_sha256=sha,required_bytes=total,unique_files=len(unique))
        for worker in WORKERS:
            state,inventory=self.inventory(db,worker)
            if any(sha in inventory and inventory[sha]['size_bytes']!=size for sha,size in unique.items()):state='INVALID_INVENTORY';inventory={}
            cached={};files=[]
            for sha_file,size in unique.items():
                proof=inventory.get(sha_file)
                verified=bool(state=='REPORTED_FRESH' and proof and proof['state']=='VERIFIED' and proof['size_bytes']==size and proof['verified_bytes']==size and numeric(proof['last_verified_at_ns'],integer=True,maximum=2**63-1))
                cached[sha_file]=size if verified else 0
                files.append(dict(sha256=sha_file,size_bytes=size,cached_bytes=size if verified else 0 if state=='REPORTED_FRESH' else None,
                                  status='VERIFIED_WHOLE_FILE' if verified else 'NOT_CACHED' if state=='REPORTED_FRESH' else state))
            known=state=='REPORTED_FRESH';used=sum(cached.values()) if known else None
            base['workers'].append(dict(worker_id=worker,inventory_status=state,cached_bytes=used,required_bytes=total,
                                        coverage_percent=100*used/total if known and total else None,complete=all(f['status']=='VERIFIED_WHOLE_FILE' for f in files) if known else None,files=files))
        # Logical paths retained only for the owned manifest; aliases do not duplicate coverage.
        base['files']=[dict(path=e['path'],sha256=e['sha256'],size_bytes=e['size_bytes']) for e in manifest['entries'] if e['type']=='file']
        return base
    def inventory(self,db,worker):
        needed={'cache_registry_workers':{'worker_id','auth_principal','auth_state','enabled','last_seen_ns'},
                'cache_registry_sessions':{'session_id','worker_id','cache_id','cache_epoch','controller_epoch','auth_principal','authenticated_at_ns','state','last_sequence','has_full_snapshot','inventory_updated_at_ns','fresh_until_ns','last_seen_ns','created_at_ns'},
                'cache_registry_identities':{'cache_id','worker_id','epoch_high_water','retired'},
                'cache_registry_entries':{'session_id','worker_id','cache_id','cache_epoch','sha256','size_bytes','state','verified_bytes','inventory_sequence','last_verified_at_ns','updated_at_ns'}}
        if not all(db.has(table,fields) for table,fields in needed.items()):return 'REGISTRY_UNAVAILABLE',{}
        workers=db.rows('cache_registry_workers',tuple(needed['cache_registry_workers']),'worker_id=?',(worker,),limit=2)
        sessions=db.rows('cache_registry_sessions',tuple(needed['cache_registry_sessions']),'worker_id=?',(worker,),order='created_at_ns DESC',limit=2)
        if len(workers)!=1 or not sessions:return 'NOT_REPORTED',{}
        session=sessions[0];w=workers[0];now=int(self.publication.now*1e9)
        identities=db.rows('cache_registry_identities',tuple(needed['cache_registry_identities']),'cache_id=? AND worker_id=?',(session['cache_id'],worker),limit=2)
        epoch=self.publication.descriptor('registry').get('controller_epoch')
        valid=(len(identities)==1 and isinstance(epoch,str) and bool(epoch) and session['controller_epoch']==epoch and
               w['enabled']==1 and w['auth_state']=='ENROLLED' and text(w['auth_principal']) is not None and session['auth_principal']==w['auth_principal'] and
               identities[0]['retired']==0 and identities[0]['epoch_high_water']==session['cache_epoch'] and session['state']=='ACTIVE' and session['has_full_snapshot']==1 and
               numeric(session['last_sequence'],integer=True) and session['last_sequence']>=1 and numeric(session['authenticated_at_ns'],integer=True,maximum=2**63-1) and
               all(numeric(session[k],integer=True,maximum=2**63-1) for k in ('inventory_updated_at_ns','fresh_until_ns','last_seen_ns')) and
               numeric(w['last_seen_ns'],integer=True,maximum=2**63-1) and session['inventory_updated_at_ns']<=now<session['fresh_until_ns'] and
               0<=now-session['last_seen_ns']<=15e9 and 0<=now-w['last_seen_ns']<=15e9)
        if not valid:return 'STALE_OR_UNTRUSTED',{}
        entries=db.rows('cache_registry_entries',tuple(needed['cache_registry_entries']),'session_id=? AND worker_id=?',(session['session_id'],worker),limit=10001)
        if len(entries)>10000:return 'REGISTRY_LIMIT',{}
        result={}
        for entry in entries:
            if entry['cache_id']!=session['cache_id'] or entry['cache_epoch']!=session['cache_epoch'] or not numeric(entry['inventory_sequence'],integer=True) or entry['inventory_sequence']>session['last_sequence'] or not numeric(entry['updated_at_ns'],integer=True,maximum=2**63-1) or entry['updated_at_ns']>session['inventory_updated_at_ns'] or entry['last_verified_at_ns'] is not None and (not numeric(entry['last_verified_at_ns'],integer=True,maximum=2**63-1) or entry['last_verified_at_ns']>session['inventory_updated_at_ns']):return 'INVALID_INVENTORY',{}
            if (not digest(entry['sha256']) or not numeric(entry['size_bytes'],integer=True) or entry['state'] not in ('VERIFIED','UNVERIFIED','MISSING','CORRUPT','REMOVED') or
                entry['state']=='VERIFIED' and (entry['verified_bytes']!=entry['size_bytes'] or entry['last_verified_at_ns'] is None) or
                entry['state']!='VERIFIED' and entry['verified_bytes']!=0):return 'INVALID_INVENTORY',{}
            if entry['sha256'] in result:return 'INVALID_INVENTORY',{}
            result[entry['sha256']]=entry
        return 'REPORTED_FRESH',result
