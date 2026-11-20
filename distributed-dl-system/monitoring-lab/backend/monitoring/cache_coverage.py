"""Pure evidence-based logical coverage. No physical-storage or network claims."""
from dataclasses import replace
from .cache_schema import CacheFile


def union_ranges(ranges):
    merged=[]
    for start,end in sorted(ranges):
        if merged and start<=merged[-1][1]:merged[-1][1]=max(merged[-1][1],end)
        else:merged.append([start,end])
    return merged


def inventory_status(inventory,at):
    if inventory is None:return 'not_reported'
    if not inventory.authenticated or not inventory.sequence:return 'untrusted'
    if not inventory.observed_at<=at<inventory.fresh_until:return 'stale'
    return 'fresh' if inventory.full_snapshot else 'incomplete'


def file_coverage(file,inventory,at):
    status=inventory_status(inventory,at)
    result={'path':file.path,'sha256':file.sha256,'size_bytes':file.size_bytes,'cached_bytes':None,
            'proven_lower_bound_bytes':0,'complete':None,'coverage_state':'unknown','proof':'none',
            'verified_ranges':[],'quality_flags':[]}
    if file.sha256 is None or file.size_bytes is None:
        result['quality_flags']=['missing_manifest_metadata'];return result
    if status not in ('fresh','incomplete'):
        result['quality_flags']=['inventory_'+status];return result
    obj=next((obj for obj in inventory.objects if obj.sha256==file.sha256),None)
    exact=status=='fresh'
    complete=False;ranges=[];proof='none';flags=[]
    if obj is not None:
        if obj.size_bytes!=file.size_bytes:
            exact=False;flags.append('object_size_mismatch')
        elif obj.state=='verified':
            if obj.verified_at is not None and obj.verified_at<=inventory.observed_at:
                ranges=[[0,file.size_bytes]];complete=True;proof='whole_file'
            else:exact=False;flags.append('missing_verification')
        elif obj.state=='partial':
            proof='verified_chunks'
            if not obj.chunks:exact=False;flags.append('missing_chunk_metadata')
            expected={(chunk.offset,chunk.length,chunk.sha256) for chunk in file.chunk_map or ()}
            if file.chunk_map is None:exact=False;flags.append('missing_chunk_manifest')
            for chunk in obj.chunks:
                if chunk.file_sha256!=file.sha256 or (chunk.offset,chunk.length,chunk.sha256) not in expected or chunk.offset+chunk.length>file.size_bytes or chunk.verified_at is None or chunk.verified_at>inventory.observed_at:
                    exact=False;flags.append('invalid_chunk_proof')
                else:ranges.append([chunk.offset,chunk.offset+chunk.length])
            ranges=union_ranges(ranges)
            complete=bool(file.size_bytes and ranges==[[0,file.size_bytes]])
        else:flags.append('object_'+obj.state)
    lower=sum(end-start for start,end in ranges)
    result.update(proven_lower_bound_bytes=lower,proof=proof,verified_ranges=ranges,quality_flags=sorted(set(flags+([] if status=='fresh' else ['incomplete_inventory']))))
    if exact or complete:
        result.update(cached_bytes=lower,complete=complete,coverage_state='complete' if complete else 'partial' if lower else 'missing')
    return result


def dataset_coverage(dataset,inventory,at):
    # Logical aliases reference the same immutable content; count its bytes once.
    unique={}
    for file in dataset.files:unique.setdefault(file.sha256 or 'unknown:'+file.path,file)
    rows=[file_coverage(file,inventory,at) for file in unique.values()]
    for row in rows:row['paths']=[file.path for file in dataset.files if file.sha256==row['sha256']] if row['sha256'] else [row['path']]
    metadata=dataset.manifest_complete and all(file.sha256 is not None and file.size_bytes is not None for file in unique.values())
    required=sum(file.size_bytes for file in unique.values()) if metadata else None
    known=metadata and inventory_status(inventory,at) in ('fresh','incomplete') and all(row['cached_bytes'] is not None for row in rows)
    if not rows and inventory_status(inventory,at)!='fresh':known=False
    cached=sum(row['cached_bytes'] for row in rows) if known else None
    complete=all(row['complete'] is True for row in rows) if known else None
    return {'worker_id':inventory.worker_id if inventory else None,'inventory_status':inventory_status(inventory,at),
            'required_bytes':required,'cached_bytes':cached,'proven_lower_bound_bytes':sum(row['proven_lower_bound_bytes'] for row in rows),
            'coverage_percent':100*cached/required if cached is not None and required else None,
            'complete':complete,'coverage_state':'unknown' if cached is None else 'complete' if complete else 'partial' if cached else 'missing',
            'unique_objects':len(rows),'complete_objects':sum(row['complete'] is True for row in rows),
            'local_bytes':cached,'remote_required_bytes':required-cached if cached is not None else None,
            'transfer_savings_estimate_bytes':cached,'estimate_basis':'one full staging pass; logical application payload, not measured network savings',
            'files':rows}


def worker_usage(inventory,at,files=()):
    status=inventory_status(inventory,at)
    catalog={}
    for file in files:
        if file.sha256 is None or file.size_bytes is None:continue
        old=catalog.get(file.sha256)
        if old is None:catalog[file.sha256]=file
        elif file.chunk_map is not None:catalog[file.sha256]=replace(old,chunk_map=tuple(dict.fromkeys((old.chunk_map or ())+file.chunk_map)))
    rows=[file_coverage(catalog.get(obj.sha256,CacheFile('object',obj.sha256,obj.size_bytes)),inventory,at) for obj in inventory.objects]
    known=status=='fresh' and all(row['cached_bytes'] is not None for row in rows)
    used=sum(row['cached_bytes'] for row in rows) if known else None
    capacity=inventory.capacity_bytes
    hits,misses=inventory.lookup_hits,inventory.lookup_misses
    if status!='fresh':hits=misses=None
    return {'worker_id':inventory.worker_id,'inventory_status':status,'observed_at':inventory.observed_at,
            'cache_id':inventory.cache_id,'epoch':inventory.epoch,'sequence':inventory.sequence,
            'logical_verified_bytes':used,'proven_lower_bound_bytes':sum(row['proven_lower_bound_bytes'] for row in rows),
            'capacity_bytes':capacity,'utilization_percent':100*used/capacity if used is not None and capacity else None,
            'physical_allocated_bytes':None,'disk_total_bytes':inventory.disk_total_bytes,
            'disk_used_bytes':inventory.disk_total_bytes-inventory.disk_free_bytes if inventory.disk_total_bytes is not None and inventory.disk_free_bytes is not None else None,
            'lookup_hits':hits,'lookup_misses':misses,'hit_ratio_percent':100*hits/(hits+misses) if hits is not None and misses is not None and hits+misses else None,
            'lookup_scope':'application requests since this cache epoch; not FS-Cache I/O',
            'over_capacity':used>capacity if used is not None and capacity is not None else None}
