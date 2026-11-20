"""Bounded cache projections with explicit, separate layer provenance."""
from dataclasses import asdict

from .cache_coverage import dataset_coverage,worker_usage
from .cache_demo import DemoCacheRegistryAdapter,SCENARIOS,WORKERS,fscache_fixture
from .cache_schema import CacheRegistryUnavailable
from .demo import stamp


def snapshot(scenario,at):
    result={'schema_version':1,'origin':'simulated','snapshot_at':stamp(at),'scenario':scenario,'scenarios':SCENARIOS,
            'application':{'layer':'application_cache','label':'Application cache','source_id':'demo-cache-v1','origin':'simulated',
                           'registry_status':'available','observed_at':stamp(at),'datasets':[],'workers':[],'evictions':[],
                           'usage_basis':'Unique verified logical content/range bytes per worker, not physical allocation; shared datasets counted once.',
                           'estimate_basis':'One full staging pass of the selected dataset on each worker; not measured network savings.'},
            'fscache':fscache_fixture(stamp(at)),
            'nfs':{'layer':'nfs_storage','label':'NFS storage','status':'separate_view','route':'/nfs',
                   'note':'NFS payload throughput is a separate observation. Do not add it to application cache bytes or FS-Cache savings.'},
            'cross_layer_total_bytes':None,'cross_layer_savings_bytes':None,
            'warnings':['SIMULATED_CACHE_DATA','LAYERS_NOT_ADDITIVE','PHYSICAL_CACHE_ALLOCATION_UNKNOWN']}
    app=result['application']
    try:registry=DemoCacheRegistryAdapter(scenario).snapshot(at)
    except CacheRegistryUnavailable:
        app.update(registry_status='unavailable',observed_at=None,reason='Cache registry unavailable. Inventory and coverage are unknown, not empty.')
        result['warnings'].append('CACHE_REGISTRY_UNAVAILABLE');return result
    inventories={inventory.worker_id:inventory for inventory in registry.inventories}
    for dataset in registry.datasets:
        rows=[]
        for worker in WORKERS:
            row=dataset_coverage(dataset,inventories.get(worker),at);row['worker_id']=worker
            rows.append(row)
        app['datasets'].append({'id':dataset.id,'name':dataset.name,'version':dataset.version,'manifest_sha256':dataset.manifest_sha256,
                                'manifest_complete':dataset.manifest_complete,'origin':'simulated','layer':'application_cache',
                                'source_id':'demo-cache-v1','observed_at':stamp(registry.observed_at),
                                'required_bytes':rows[0]['required_bytes'],'logical_file_paths':len(dataset.files),
                                'unique_objects':rows[0]['unique_objects'],
                                'cached_workers':[row['worker_id'] for row in rows if row['complete'] is True],
                                'partial_workers':[row['worker_id'] for row in rows if row['coverage_state']=='partial'],
                                'unknown_workers':[row['worker_id'] for row in rows if row['coverage_state']=='unknown'],
                                'workers':rows})
    files=[file for dataset in registry.datasets for file in dataset.files]
    app['workers']=[{**worker_usage(inventory,at,files),'observed_at':stamp(inventory.observed_at),'layer':'application_cache',
                     'origin':'simulated','source_id':'demo-cache-v1'} for inventory in registry.inventories]
    app['evictions']=[{**asdict(event),'observed_at':stamp(event.observed_at),'layer':'application_cache','source_id':'demo-cache-v1',
                       'origin':'simulated','kind':'eviction','bytes_basis':'logical object bytes, not allocated blocks'} for event in registry.evictions if event.observed_at<=at]
    if any(row['inventory_status']!='fresh' for row in app['workers']):result['warnings'].append('INVENTORY_NOT_FRESH')
    return result


def summary(data):
    # Detail evidence is available only through the explicit dataset route.
    return {**data,'application':{**data['application'],'datasets':[
        {**dataset,'workers':[{key:value for key,value in worker.items() if key!='files'} for worker in dataset['workers']]}
        for dataset in data['application']['datasets']]}}
