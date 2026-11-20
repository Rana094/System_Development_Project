from dataclasses import replace
import json
from pathlib import Path
import socket
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'backend'))
from monitoring import create_app,demo,cache_views
from monitoring.cache_schema import (CacheChunk,CacheChunkSpec,CacheDataset,CacheFile,CacheObject,
    CacheRegistryAdapter,CacheRegistrySnapshot,WorkerCacheInventory)
from monitoring.cache_demo import DemoCacheRegistryAdapter,MB,digest
from monitoring.cache_coverage import dataset_coverage,file_coverage,worker_usage,union_ranges

AT=1795000000
FILE=CacheFile('data.bin',digest('test-file'),100,
               (CacheChunkSpec(0,60,digest('part-a')),CacheChunkSpec(40,40,digest('part-b')),CacheChunkSpec(80,20,digest('part-c'))))
DATASET=CacheDataset('test','Test','1',digest('test-manifest'),(FILE,))

def inventory(objects=(),**changes):
    return replace(WorkerCacheInventory('pi01','cache-pi01','epoch-1',1,AT,AT+30,True,True,tuple(objects),1000,10000,9000),**changes)

def whole(size=100,**changes):return replace(CacheObject(FILE.sha256,size,'verified',AT),**changes)

def chunk(spec,**changes):return replace(CacheChunk(FILE.sha256,spec.sha256,spec.offset,spec.length,AT),**changes)


class CacheCoverageTests(unittest.TestCase):
    def test_distribution_502_500_0_and_local_remote_estimates(self):
        data=cache_views.snapshot('distribution',AT);dataset=data['application']['datasets'][0]
        self.assertEqual(dataset['required_bytes'],502*MB)
        self.assertEqual(dataset['cached_workers'],['pi01'])
        self.assertEqual([row['cached_bytes'] for row in dataset['workers']],[502*MB,500*MB,0])
        self.assertAlmostEqual(dataset['workers'][1]['coverage_percent'],100*500/502)
        self.assertEqual(dataset['workers'][1]['remote_required_bytes'],2*MB)
        self.assertEqual(dataset['workers'][2]['remote_required_bytes'],502*MB)
        self.assertEqual(dataset['workers'][1]['transfer_savings_estimate_bytes'],500*MB)

    def test_whole_file_requires_exact_size_digest_and_verification(self):
        self.assertEqual(file_coverage(FILE,inventory([whole()]),AT)['cached_bytes'],100)
        for obj in (whole(99),whole(verified_at=None),whole(verified_at=AT+1)):
            self.assertIsNone(file_coverage(FILE,inventory([obj]),AT)['cached_bytes'])
        other=replace(whole(),sha256=digest('not-file'))
        self.assertEqual(file_coverage(FILE,inventory([other]),AT)['cached_bytes'],0)
        for state in ('unverified','corrupt','missing','removed'):
            self.assertEqual(file_coverage(FILE,inventory([whole(state=state)]),AT)['cached_bytes'],0)

    def test_chunk_union_not_sum_and_no_whole_file_plus_chunk_double_count(self):
        parts=tuple(chunk(spec) for spec in FILE.chunk_map[:2])
        partial=CacheObject(FILE.sha256,100,'partial',chunks=parts+(parts[0],))
        row=file_coverage(FILE,inventory([partial]),AT)
        self.assertEqual(row['cached_bytes'],80);self.assertEqual(row['verified_ranges'],[[0,80]])
        self.assertEqual(row['coverage_state'],'partial')
        row=file_coverage(FILE,inventory([replace(partial,chunks=parts+(chunk(FILE.chunk_map[2]),))]),AT)
        self.assertTrue(row['complete']);self.assertEqual(row['cached_bytes'],100)
        full=whole(chunks=parts)
        self.assertEqual(file_coverage(FILE,inventory([full]),AT)['cached_bytes'],100)
        self.assertEqual(union_ranges([(0,2),(2,4),(1,3),(10,11)]),[[0,4],[10,11]])

    def test_claimed_partial_bytes_never_prove_coverage(self):
        obj=CacheObject(FILE.sha256,100,'partial',reported_bytes=99)
        row=file_coverage(FILE,inventory([obj]),AT)
        self.assertIsNone(row['cached_bytes']);self.assertEqual(row['proven_lower_bound_bytes'],0)
        self.assertIn('missing_chunk_metadata',row['quality_flags'])

    def test_chunks_require_manifest_binding_digest_range_and_time(self):
        good=chunk(FILE.chunk_map[0])
        for bad in (replace(good,file_sha256=digest('wrong-parent')),replace(good,sha256=digest('wrong-chunk')),
                    replace(good,offset=60),replace(good,length=101),replace(good,verified_at=None),replace(good,verified_at=AT+1)):
            obj=CacheObject(FILE.sha256,100,'partial',chunks=(good,bad))
            row=file_coverage(FILE,inventory([obj]),AT)
            self.assertIsNone(row['cached_bytes']);self.assertEqual(row['proven_lower_bound_bytes'],60)
            self.assertIn('invalid_chunk_proof',row['quality_flags'])
        row=file_coverage(replace(FILE,chunk_map=None),inventory([CacheObject(FILE.sha256,100,'partial',chunks=(good,))]),AT)
        self.assertIsNone(row['cached_bytes']);self.assertEqual(row['proven_lower_bound_bytes'],0)

    def test_missing_manifest_metadata_and_incomplete_manifest_do_not_guess(self):
        for file in (replace(FILE,size_bytes=None,chunk_map=None),replace(FILE,sha256=None)):
            row=file_coverage(file,inventory([whole()]),AT)
            self.assertIsNone(row['cached_bytes']);self.assertEqual(row['coverage_state'],'unknown')
        row=dataset_coverage(replace(DATASET,manifest_complete=False),inventory([whole()]),AT)
        self.assertIsNone(row['required_bytes']);self.assertIsNone(row['coverage_percent'])
        self.assertEqual(row['proven_lower_bound_bytes'],100)

    def test_aliases_and_shared_datasets_do_not_double_count_usage(self):
        aliases=replace(DATASET,files=(FILE,replace(FILE,path='mirror/data.bin')))
        row=dataset_coverage(aliases,inventory([whole()]),AT)
        self.assertEqual(row['required_bytes'],100);self.assertEqual(row['cached_bytes'],100)
        self.assertEqual(row['files'][0]['paths'],['data.bin','mirror/data.bin'])
        data=cache_views.snapshot('distribution',AT)
        self.assertEqual(data['application']['workers'][0]['logical_verified_bytes'],506*MB)
        self.assertEqual(data['application']['workers'][1]['logical_verified_bytes'],506*MB)
        self.assertEqual(data['application']['datasets'][2]['required_bytes'],500*MB)
        self.assertIsNone(data['cross_layer_total_bytes']);self.assertIsNone(data['cross_layer_savings_bytes'])
        self.assertIsNone(data['application']['workers'][0]['physical_allocated_bytes'])

    def test_empty_and_missing_zero_byte_file_have_distinct_completeness(self):
        empty=replace(DATASET,files=())
        self.assertTrue(dataset_coverage(empty,inventory(),AT)['complete'])
        zero=replace(FILE,size_bytes=0,chunk_map=None)
        row=dataset_coverage(replace(DATASET,files=(zero,)),inventory(),AT)
        self.assertFalse(row['complete']);self.assertIsNone(row['coverage_percent'])
        self.assertTrue(file_coverage(zero,inventory([whole(0)]),AT)['complete'])

    def test_stale_untrusted_future_missing_inventory_is_unknown(self):
        for inv in (None,inventory([whole()],observed_at=AT-40,fresh_until=AT-10),
                    inventory([whole()],authenticated=False),inventory([whole()],sequence=0),
                    inventory([whole()],observed_at=AT+1,fresh_until=AT+30)):
            row=dataset_coverage(DATASET,inv,AT)
            self.assertIsNone(row['cached_bytes']);self.assertEqual(row['proven_lower_bound_bytes'],0)
        incomplete=inventory(full_snapshot=False)
        self.assertIsNone(dataset_coverage(DATASET,incomplete,AT)['cached_bytes'])
        self.assertTrue(dataset_coverage(DATASET,inventory([whole()],full_snapshot=False),AT)['complete'])

    def test_eviction_removes_current_coverage_without_rewriting_history(self):
        before=cache_views.snapshot('distribution',AT)
        after=cache_views.snapshot('eviction',AT)
        self.assertEqual(before['application']['datasets'][0]['workers'][1]['cached_bytes'],500*MB)
        self.assertEqual(after['application']['datasets'][0]['workers'][1]['cached_bytes'],0)
        self.assertEqual(after['application']['evictions'][0]['bytes_removed'],500*MB)
        self.assertEqual(after['application']['workers'][1]['logical_verified_bytes'],6*MB)
        self.assertEqual(before['application']['evictions'],[])

    def test_chunk_fixture_and_metadata_missing_fixture(self):
        row=cache_views.snapshot('verified_chunks',AT)['application']['datasets'][0]['workers'][1]
        self.assertEqual(row['cached_bytes'],500*MB);self.assertEqual(row['files'][0]['proof'],'verified_chunks')
        data=cache_views.snapshot('missing_metadata',AT)['application']['datasets'][0]
        self.assertIsNone(data['required_bytes']);self.assertIsNone(data['workers'][0]['cached_bytes'])
        self.assertEqual(data['workers'][0]['proven_lower_bound_bytes'],500*MB)

    def test_lookup_ratio_only_from_compatible_known_counts(self):
        row=worker_usage(inventory(lookup_hits=80,lookup_misses=20),AT)
        self.assertEqual(row['hit_ratio_percent'],80)
        for hits,misses in ((None,1),(1,None),(0,0)):
            self.assertIsNone(worker_usage(inventory(lookup_hits=hits,lookup_misses=misses),AT)['hit_ratio_percent'])
        fs=cache_views.snapshot('distribution',AT)['fscache']
        self.assertEqual(fs['workers'][0]['read_operations_total'],4200)
        self.assertTrue(all(row['hit_ratio_percent'] is None for row in fs['workers']))
        self.assertTrue(all(row['lookup_hits'] is None for row in fs['workers']))

    def test_schema_bounds_duplicates_and_inconsistent_sizes(self):
        for call in (lambda:CacheFile('../bad',None,None),lambda:replace(FILE,size_bytes=-1),
                     lambda:replace(FILE,size_bytes=True),lambda:replace(FILE,sha256='bad'),
                     lambda:CacheChunkSpec(0,0,digest('bad')),lambda:replace(FILE,chunk_map=(CacheChunkSpec(99,2,digest('outside')),)),
                     lambda:replace(DATASET,files=(FILE,FILE)),lambda:replace(DATASET,files=(FILE,replace(FILE,path='other',size_bytes=101))),
                     lambda:inventory([whole(),whole()]),lambda:inventory(disk_free_bytes=10001),
                     lambda:CacheRegistrySnapshot((DATASET,DATASET),(),(),AT)):
            with self.assertRaises(ValueError):call()
        self.assertIsInstance(DemoCacheRegistryAdapter(),CacheRegistryAdapter)
        self.assertEqual(DemoCacheRegistryAdapter().snapshot(AT),DemoCacheRegistryAdapter().snapshot(AT))

    def test_frontend_fixtures_are_frozen_backend_contract_responses(self):
        fixtures=json.loads((ROOT/'frontend/src/cache/cache-test-fixtures.json').read_text())
        for scenario,fixture in fixtures.items():
            data=cache_views.snapshot(scenario,AT)
            self.assertEqual(fixture['snapshot'],cache_views.summary(data))
            for detail in fixture['details'].values():
                self.assertIn(detail['dataset'],data['application']['datasets'])


class CacheApiTests(unittest.TestCase):
    def setUp(self):
        (ROOT/'var/tests').mkdir(parents=True,exist_ok=True)
        self.tmp=tempfile.TemporaryDirectory(dir=ROOT/'var/tests');self.addCleanup(self.tmp.cleanup)
        self.values={'TESTING':True,'MONITORING_DATABASE':str(Path(self.tmp.name)/'cache.sqlite3')}
        self.app=create_app(self.values);self.client=self.app.test_client();self.prefix='/api/monitoring/v1'
        self.clock=patch.object(demo.time,'time',return_value=AT);self.clock.start();self.addCleanup(self.clock.stop)
        self.admin()
    def admin(self):
        session=self.client.get(self.prefix+'/auth/session').json['data']
        self.assertEqual(self.client.post(self.prefix+'/auth/login',json={'identity':'demo-admin'},headers={'X-CSRF-Token':session['csrf']}).status_code,200)
    def get(self,path='',**args):return self.client.get(self.prefix+'/admin/cache'+path,query_string=args)

    def test_api_distribution_and_detail_provenance(self):
        response=self.get();self.assertEqual(response.status_code,200)
        data=response.json['data'];self.assertEqual(data['application']['layer'],'application_cache')
        self.assertEqual(data['fscache']['layer'],'linux_fscache');self.assertEqual(data['nfs']['layer'],'nfs_storage')
        self.assertNotIn('files',data['application']['datasets'][0]['workers'][0])
        detail=self.get('/datasets/demo-502',at=data['snapshot_at']).json['data']
        self.assertEqual(detail['snapshot_at'],data['snapshot_at'])
        self.assertEqual(detail['dataset']['workers'][1]['cached_bytes'],500*MB)
        self.assertEqual(len(detail['dataset']['workers'][1]['files']),2)
        self.assertEqual(self.get('/datasets/not-found').status_code,404)

    def test_registry_failure_does_not_claim_empty_cache_and_fscache_survives(self):
        response=self.get(scenario='registry_unavailable');self.assertEqual(response.status_code,200)
        data=response.json['data'];self.assertTrue(response.json['meta']['partial'])
        self.assertEqual(data['application']['registry_status'],'unavailable')
        self.assertIsNone(data['application']['observed_at']);self.assertEqual(data['application']['workers'],[])
        self.assertEqual(data['fscache']['workers'][0]['read_operations_total'],4200)
        self.assertEqual(self.get('/datasets/demo-502',scenario='registry_unavailable').status_code,503)

    def test_permission_boundary_and_no_live_instantiation(self):
        anon=self.app.test_client()
        for path in ('','/datasets/demo-502'):
            self.assertEqual(anon.get(self.prefix+'/admin/cache'+path).status_code,401)
        anon.get(self.prefix+'/auth/session')
        self.assertEqual(anon.get(self.prefix+'/admin/cache').status_code,403)
        live=create_app({**self.values,'MONITORING_MODE':'live','MONITORING_DATABASE':str(Path(self.tmp.name)/'live.sqlite3')})
        with patch('monitoring.cache_views.DemoCacheRegistryAdapter',side_effect=AssertionError('No live demo construction')):
            self.assertEqual(live.test_client().get(self.prefix+'/admin/cache').status_code,503)
        self.assertEqual(anon.get(self.prefix+'/metrics/latest?name=cache.verified_bytes&scope=cache&entity_id=pi01').status_code,400)

    def test_filter_bounds_methods_and_offline_requests(self):
        for args in ({'scenario':'bad'},{'url':'http://pi01'},{'at':'bad'}):self.assertEqual(self.get(**args).status_code,400)
        self.assertEqual(self.client.get(self.prefix+'/admin/cache?scenario=distribution&scenario=eviction').status_code,400)
        self.assertEqual(self.client.post(self.prefix+'/admin/cache').status_code,405)
        with patch.object(socket.socket,'connect',side_effect=AssertionError('No network')),patch('sqlite3.connect',side_effect=AssertionError('No source DB')):
            self.assertEqual(self.get().status_code,200)
            self.assertEqual(self.get('/datasets/demo-502').status_code,200)
        self.assertEqual(self.get().json['data'],self.get().json['data'])

    def test_scenarios_and_stale_are_explicit(self):
        for scenario in ('distribution','verified_chunks','missing_metadata','eviction','registry_unavailable','stale_inventory'):
            with self.subTest(scenario=scenario):self.assertEqual(self.get(scenario=scenario).status_code,200)
        worker=self.get(scenario='stale_inventory').json['data']['application']['workers'][1]
        self.assertEqual(worker['inventory_status'],'stale');self.assertIsNone(worker['logical_verified_bytes'])
        self.assertIsNone(worker['hit_ratio_percent'])

if __name__=='__main__':unittest.main()
