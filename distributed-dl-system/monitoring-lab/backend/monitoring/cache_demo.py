"""Pure deterministic fixtures. No filesystem, registry DB, procfs or worker reads."""
from dataclasses import replace
from hashlib import sha256

from .cache_schema import (CacheChunk,CacheChunkSpec,CacheDataset,CacheEviction,CacheFile,
                          CacheObject,CacheRegistrySnapshot,CacheRegistryUnavailable,WorkerCacheInventory)

WORKERS=('pi01','pi02','pi03')
SCENARIOS={'distribution':'502 MB distribution','verified_chunks':'Verified chunk coverage',
           'missing_metadata':'Missing metadata','eviction':'Cache eviction',
           'registry_unavailable':'Cache registry unavailable','stale_inventory':'Stale inventory'}
MB=1_000_000

def digest(label):return sha256(('monitoring-demo:'+label).encode()).hexdigest()


def datasets(scenario):
    train=CacheFile('train.bin',digest('train'),500*MB)
    labels=CacheFile('labels.bin',digest('labels'),2*MB)
    if scenario=='missing_metadata':labels=replace(labels,size_bytes=None)
    if scenario=='verified_chunks':
        combined=CacheFile('dataset.bin',digest('combined'),502*MB,
                           (CacheChunkSpec(0,500*MB,digest('combined-500')),CacheChunkSpec(500*MB,2*MB,digest('combined-2'))))
        files=(combined,)
    else:files=(train,labels)
    blocks=tuple(CacheChunkSpec(offset*MB,length*MB,digest(f'chunk-{offset}-{length}')) for offset,length in ((0,2),(2,2),(0,3),(2,4),(6,2)))
    return (CacheDataset('demo-502','Training dataset · 502 MB','2' if scenario=='verified_chunks' else '1',
                         digest('manifest-combined-v2' if scenario=='verified_chunks' else 'manifest-training-v1'),files,scenario!='missing_metadata'),
            CacheDataset('demo-chunks','Chunked validation set','2',digest('manifest-chunks'),(CacheFile('validation.bin',digest('validation'),8*MB,blocks),)),
            CacheDataset('demo-shared','Shared training aliases','1',digest('manifest-shared'),(train,replace(train,path='mirror/train.bin'))),
            CacheDataset('demo-unknown','Legacy dataset · metadata incomplete','unknown',digest('manifest-unknown'),(CacheFile('legacy.bin',None,None),),False))


class DemoCacheRegistryAdapter:
    def __init__(self,scenario='distribution'):
        if scenario not in SCENARIOS:raise ValueError('Unknown cache scenario')
        self.scenario=scenario

    def snapshot(self,requested_at):
        if self.scenario=='registry_unavailable':raise CacheRegistryUnavailable('Demo cache registry unavailable')
        catalog=datasets(self.scenario);inventories=[]
        for index,worker in enumerate(WORKERS):
            observed=requested_at-120 if self.scenario=='stale_inventory' and worker=='pi02' else requested_at
            objects=[]
            if index<2:
                if self.scenario=='verified_chunks':
                    file=catalog[0].files[0]
                    objects.append(CacheObject(file.sha256,file.size_bytes,'verified',observed) if index==0 else
                                   CacheObject(file.sha256,file.size_bytes,'partial',chunks=(CacheChunk(file.sha256,digest('combined-500'),0,500*MB,observed),)))
                    objects.append(CacheObject(digest('train'),500*MB,'verified',observed))  # Separate content for shared dataset.
                else:
                    objects.append(CacheObject(digest('train'),500*MB,'removed' if self.scenario=='eviction' and index==1 else 'verified',observed))
                    if index==0:objects.append(CacheObject(digest('labels'),2*MB,'verified',observed))
                parts=catalog[1].files[0].chunk_map[:2] if index==0 else catalog[1].files[0].chunk_map[2:4]
                objects.append(CacheObject(digest('validation'),8*MB,'partial',chunks=tuple(CacheChunk(digest('validation'),part.sha256,part.offset,part.length,observed) for part in parts)))
            inventories.append(WorkerCacheInventory(worker,'cache-'+worker,'demo-epoch-1',12,observed,observed+30,True,True,
                                                    tuple(objects),2_000*MB,64_000*MB,(48_000-index*2_000)*MB,
                                                    80 if index==0 else None if index==1 else 0,
                                                    20 if index==0 else None if index==1 else 10))
        # A current eviction is distinct from an unexplained CACHE_REMOVED event.
        events=(CacheEviction('demo-eviction-pi02','pi02',digest('train'),500*MB,requested_at-300,'Synthetic quota-pressure eviction'),) if self.scenario=='eviction' else ()
        return CacheRegistrySnapshot(catalog,tuple(inventories),events,requested_at)


def fscache_fixture(at):
    """Version-labeled normalized fixture, NOT a procfs parser or hit/miss exporter."""
    return {'layer':'linux_fscache','label':'Linux FS-Cache','source_id':'demo-fscache-v1','origin':'simulated',
            'snapshot_at':at,'scope':'worker-wide kernel cache; not dataset attributable','schema_profile':'synthetic-current-fscache-stats',
            'workers':[{'worker_id':worker,'status':['available','disabled','statistics_unavailable'][index],
                        'read_operations_total':4200 if index==0 else None,'write_operations_total':900 if index==0 else None,
                        'objects_culled_total':7 if index==0 else None,'backing_used_bytes':90*MB if index==0 else None,
                        'lookup_hits':None,'lookup_misses':None,'hit_ratio_percent':None,'counter_epoch':'demo-kernel-epoch-1' if index==0 else None,
                        'observed_at':at,'reason':['No compatible lookup hit/miss denominator in this profile.',
                            'FS-Cache disabled in this fixture; statistics are unavailable, not measured zero.',
                            'Statistics unavailable in this fixture; kernel configuration/version not established.'][index]} for index,worker in enumerate(WORKERS)],
            'note':'Cache I/O and culls are not application hits/misses or application evictions. No live kernel source was read.'}
