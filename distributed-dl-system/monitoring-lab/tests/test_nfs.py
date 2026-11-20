from dataclasses import replace
from pathlib import Path
import socket
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'backend'))
from monitoring import create_app, demo, nfs_views
from monitoring.nfs_schema import COUNTER_UNITS, METRICS, NfsCollector, NfsMount, NfsSample
from monitoring.nfs_counters import aggregate_windows, derive_window
from monitoring.nfs_demo import DemoNfsCollector, SCENARIOS

AT=1795000000
BASE=NfsMount('test-mount','pi01','server','/export','/mnt/test','namespace',access='rw')


def sample(at=0,*,mount=BASE,epoch='boot:mount1',state='mounted',**values):
    counters=dict(read_payload_bytes_total=1000,write_payload_bytes_total=2000,rpc_operations_total=100,
                  rpc_transmissions_total=102,rpc_rtt_microseconds_total=100000,rpc_rtt_observations_total=100)
    counters.update(values)
    return NfsSample(mount,at,epoch,state,counters)


class NfsCounterTests(unittest.TestCase):
    def test_actual_elapsed_rates_and_units(self):
        result=derive_window(sample(10),sample(15,read_payload_bytes_total=2100,write_payload_bytes_total=2200,
            rpc_operations_total=120,rpc_transmissions_total=125,rpc_rtt_microseconds_total=180000,rpc_rtt_observations_total=120))
        self.assertEqual(result.values['nfs.read.payload_rate'],220)
        self.assertEqual(result.values['nfs.write.payload_rate'],40)
        self.assertEqual(result.values['nfs.rpc.operations_rate'],4)
        self.assertAlmostEqual(result.values['nfs.rpc.rtt'],.004)
        self.assertAlmostEqual(result.values['nfs.rpc.retransmissions_rate'],.6)
        self.assertAlmostEqual(result.values['nfs.rpc.retransmission_ratio'],3/23*100)

    def test_first_observation_is_not_a_rate(self):
        result=derive_window(None,sample(15))
        self.assertTrue(all(value is None for value in result.values.values()))
        self.assertEqual(result.flags['nfs.read.payload_rate'],['no_baseline'])

    def test_zero_traffic_is_zero_but_no_rtt_observations_is_missing(self):
        result=derive_window(sample(10),sample(15))
        self.assertEqual(result.values['nfs.read.payload_rate'],0)
        self.assertEqual(result.values['nfs.rpc.operations_rate'],0)
        self.assertIsNone(result.values['nfs.rpc.rtt'])
        self.assertIsNone(result.values['nfs.rpc.retransmission_ratio'])

    def test_explicit_epoch_reset_and_next_baseline(self):
        before=sample(10)
        after=sample(15,epoch='boot:mount2')
        result=derive_window(before,after)
        self.assertTrue(all(value is None for value in result.values.values()))
        self.assertEqual(result.flags['nfs.read.payload_rate'],['counter_reset'])
        resumed=derive_window(after,sample(20,epoch='boot:mount2',read_payload_bytes_total=2000))
        self.assertEqual(resumed.values['nfs.read.payload_rate'],200)

    def test_implicit_counter_decrease_does_not_become_negative_rate(self):
        result=derive_window(sample(10),sample(15,read_payload_bytes_total=1))
        self.assertIsNone(result.values['nfs.read.payload_rate'])
        self.assertEqual(result.flags['nfs.read.payload_rate'],['counter_reset'])
        self.assertEqual(result.values['nfs.write.payload_rate'],0)

    def test_missing_counter_is_local_to_affected_metric(self):
        result=derive_window(sample(10),sample(15,rpc_rtt_microseconds_total=None,read_payload_bytes_total=2000))
        self.assertIsNone(result.values['nfs.rpc.rtt'])
        self.assertEqual(result.values['nfs.read.payload_rate'],200)
        self.assertEqual(result.flags['nfs.rpc.rtt'],['missing_counter'])

    def test_scope_identity_includes_namespace_export_and_worker(self):
        for changes in [{'namespace_id':'new'},{'export':'/other'},{'worker_id':'pi02'},{'server_id':'new'}]:
            with self.subTest(changes=changes):
                result=derive_window(sample(10),sample(15,mount=replace(BASE,**changes)))
                self.assertEqual(result.flags['nfs.read.payload_rate'],['scope_changed'])

    def test_invalid_time_and_long_sample_gap(self):
        for at,reason in [(10,'non_increasing_timestamp'),(9,'non_increasing_timestamp'),(100,'sample_gap')]:
            result=derive_window(sample(10),sample(at),max_gap_seconds=30)
            self.assertEqual(result.flags['nfs.read.payload_rate'],[reason])

    def test_unavailable_mount_and_reconnect_need_a_new_pair(self):
        unavailable=sample(15,state='unavailable',**{key:None for key in COUNTER_UNITS})
        self.assertEqual(derive_window(sample(10),unavailable).flags['nfs.read.payload_rate'],['mount_unavailable'])
        self.assertIsNone(derive_window(unavailable,sample(20)).values['nfs.read.payload_rate'])
        self.assertEqual(derive_window(sample(20),sample(25,read_payload_bytes_total=2000)).values['nfs.read.payload_rate'],200)

    def test_invalid_rpc_delta_is_not_clamped(self):
        result=derive_window(sample(10),sample(15,rpc_operations_total=200,rpc_transmissions_total=150))
        self.assertIsNone(result.values['nfs.rpc.retransmissions_rate'])
        self.assertEqual(result.flags['nfs.rpc.retransmission_ratio'],['invalid_counter_relation'])

    def test_weighted_rtt_and_retry_fraction_not_mean_of_means(self):
        one=derive_window(sample(0),sample(10,rpc_operations_total=110,rpc_transmissions_total=122,
             rpc_rtt_observations_total=110,rpc_rtt_microseconds_total=110000))
        other_mount=replace(BASE,mount_id='other',worker_id='pi02')
        two=derive_window(sample(0,mount=other_mount),sample(10,mount=other_mount,rpc_operations_total=190,
             rpc_transmissions_total=202,rpc_rtt_observations_total=190,rpc_rtt_microseconds_total=1000000))
        result=aggregate_windows([one,two])
        self.assertAlmostEqual(result['nfs.rpc.rtt']['value'],.0091)
        self.assertNotAlmostEqual(result['nfs.rpc.rtt']['value'],(.001+.01)/2)
        self.assertAlmostEqual(result['nfs.rpc.retransmission_ratio']['value'],20/120*100)

    def test_partial_coverage_and_duplicate_mount_protection(self):
        valid=derive_window(sample(0),sample(10,read_payload_bytes_total=2000))
        missing=derive_window(sample(0,mount=replace(BASE,mount_id='other')),sample(10,mount=replace(BASE,mount_id='other'),read_payload_bytes_total=None))
        value=aggregate_windows([valid,missing])['nfs.read.payload_rate']
        self.assertEqual((value['value'],value['covered_mounts'],value['selected_mounts']),(100,1,2))
        self.assertIn('partial_coverage',value['quality_flags'])
        with self.assertRaises(ValueError): aggregate_windows([valid,valid])
        with self.assertRaises(ValueError): aggregate_windows([valid,derive_window(sample(1,mount=replace(BASE,mount_id='other')),sample(11,mount=replace(BASE,mount_id='other')))])

    def test_schema_rejects_bad_counters_and_server_scope(self):
        for value in [-1,True,1.5,'1',2**64]:
            with self.subTest(value=value),self.assertRaises(ValueError):sample(read_payload_bytes_total=value)
        with self.assertRaises(ValueError):replace(sample(),role='server')
        with self.assertRaises(ValueError):replace(sample(),observed_at=float('nan'))
        with self.assertRaises(ValueError):replace(sample(),epoch='')
        with self.assertRaises(ValueError):replace(sample(),counters={'missing':0})
        self.assertEqual(sample(read_payload_bytes_total=2**63).document()['counters']['read_payload_bytes_total'],str(2**63))

    def test_demo_collector_interface_and_all_scenarios(self):
        for scenario in SCENARIOS:
            collector=DemoNfsCollector(scenario,AT)
            self.assertIsInstance(collector,NfsCollector)
            self.assertEqual([item.document() for item in collector.sample(AT)],[item.document() for item in collector.sample(AT)])
            self.assertEqual(len(collector.sample(AT)),4)


class NfsApiTests(unittest.TestCase):
    def setUp(self):
        (ROOT/'var/tests').mkdir(parents=True,exist_ok=True)
        self.temp=tempfile.TemporaryDirectory(dir=ROOT/'var/tests');self.addCleanup(self.temp.cleanup)
        self.values={'TESTING':True,'MONITORING_MODE':'demo','MONITORING_BIND':'127.0.0.1','MONITORING_PORT':'8091',
                     'MONITORING_DATABASE':str(Path(self.temp.name)/'nfs.sqlite3')}
        self.app=create_app(self.values);self.client=self.app.test_client()
        clock=patch('monitoring.demo.time.time',return_value=AT);clock.start();self.addCleanup(clock.stop)
        self.prefix='/api/monitoring/v1'
        token=self.client.get(self.prefix+'/auth/session').json['data']['csrf']
        self.client.post(self.prefix+'/auth/login',json={'identity':'demo-admin'},headers={'X-CSRF-Token':token})

    def get(self,path='',**query):
        return self.client.get(self.prefix+'/admin/nfs'+path,query_string=query)

    def history(self,**query):
        return self.get('/history',**{'from':demo.stamp(AT-900),'to':demo.stamp(AT),'step_seconds':'15',**query})

    def test_admin_boundary_and_live_denial_before_collection(self):
        anonymous=self.app.test_client()
        self.assertEqual(anonymous.get(self.prefix+'/admin/nfs').status_code,401)
        anonymous.get(self.prefix+'/auth/session')
        for path in ['', '/history','/schema']:
            self.assertEqual(anonymous.get(self.prefix+'/admin/nfs'+path).status_code,403)
        live=create_app({**self.values,'MONITORING_MODE':'live','MONITORING_DATABASE':str(Path(self.temp.name)/'live.sqlite3')}).test_client()
        with patch('monitoring.nfs_views.DemoNfsCollector',side_effect=AssertionError('No live collector')):
            self.assertEqual(live.get(self.prefix+'/admin/nfs').status_code,503)
        self.assertEqual(anonymous.get(self.prefix+'/metrics/history',query_string={'name':'nfs.read.payload_rate','scope':'mount','entity_id':'pi01-inputs','from':demo.stamp(AT-60),'to':demo.stamp(AT)}).status_code,400)

    def test_healthy_mounts_client_server_distinction_and_exact_counters(self):
        response=self.get();self.assertEqual(response.status_code,200)
        data=response.json['data']
        self.assertEqual(data['summary']['health'],'healthy')
        self.assertEqual(data['summary']['mounted'],4)
        self.assertFalse(data['server']['server_metrics_available'])
        self.assertEqual(data['server']['role'],'server')
        for row in data['mounts']:
            self.assertEqual(row['role'],'client')
            self.assertIsInstance(row['counters']['read_payload_bytes_total'],str)
            self.assertEqual(row['metrics']['nfs.read.payload_rate']['scope'],'mount')
            if row['access']=='ro':self.assertEqual(row['metrics']['nfs.write.payload_rate']['value'],0)
        self.assertGreater(data['mounts'][-1]['metrics']['nfs.write.payload_rate']['value'],0)

    def test_slow_server_and_retransmission_failure_scenarios(self):
        slow=self.get(scenario='slow_server').json['data']
        self.assertEqual(slow['summary']['health'],'degraded')
        self.assertGreater(slow['summary']['metrics']['nfs.rpc.rtt']['value'],.1)
        spike=self.get(scenario='retransmission_spike',worker_id='pi02').json['data']
        self.assertGreater(spike['summary']['metrics']['nfs.rpc.retransmissions_rate']['value'],10)
        self.assertGreater(spike['summary']['metrics']['nfs.rpc.retransmission_ratio']['value'],30)
        self.assertEqual(spike['server']['status'],'not_measured')

    def test_unavailable_mount_and_missing_rpc_keep_other_metrics(self):
        unavailable=self.get(scenario='unavailable_mount').json['data']
        self.assertEqual(unavailable['summary']['unavailable'],1)
        self.assertEqual(unavailable['summary']['health'],'degraded')
        failed=next(row for row in unavailable['mounts'] if row['worker_id']=='pi03')
        self.assertTrue(all(metric['value'] is None for metric in failed['metrics'].values()))
        missing=self.get(scenario='missing_rpc',worker_id='pi02').json['data']
        self.assertGreater(missing['summary']['metrics']['nfs.read.payload_rate']['value'],0)
        self.assertIsNone(missing['summary']['metrics']['nfs.rpc.rtt']['value'])
        self.assertIsNone(missing['summary']['metrics']['nfs.rpc.operations_rate']['value'])

    def test_mount_filters_topology_and_empty_selection(self):
        data=self.get(worker_id='pi01').json['data']
        self.assertEqual(len(data['mounts']),2)
        self.assertEqual(len(data['topology']['edges']),2)
        selected=self.get(mount_id='pi01-scratch').json['data']
        self.assertEqual(selected['summary']['selected_mounts'],1)
        self.assertEqual(selected['summary']['metrics']['nfs.read.payload_rate']['entity_id'],'pi01-scratch')
        empty=self.get(state='unavailable').json['data']
        self.assertEqual(empty['mounts'],[])
        self.assertIsNone(empty['summary']['metrics']['nfs.read.payload_rate']['value'])
        failed=self.get(scenario='unavailable_mount',state='unavailable').json['data']
        self.assertEqual([row['mount_id'] for row in failed['mounts']],['pi03-inputs'])

    def test_snapshot_history_are_deterministic_and_match_windows(self):
        args={'scenario':'healthy','step_seconds':'15','at':demo.stamp(AT)}
        snapshot=self.get(**args).json['data']
        data=self.history().json['data']
        self.assertEqual(data,self.history().json['data'])
        self.assertEqual(len(data['series']),6)
        for series in data['series']:
            self.assertEqual(len(series['items']),61)
            self.assertEqual(series['items'][-1]['value'],snapshot['summary']['metrics'][series['name']]['value'])
            self.assertEqual(series['items'][-1]['unit'],METRICS[series['name']][0])
            self.assertEqual(series['items'][-1]['origin'],'simulated')

    def test_reset_is_gap_and_restores_with_new_epoch(self):
        data=self.history(scenario='counter_reset',mount_id='pi01-scratch').json['data']
        for series in data['series']:
            resets=[index for index,item in enumerate(series['items']) if 'counter_reset' in item['quality_flags']]
            self.assertEqual(len(resets),1)
            index=resets[0]
            self.assertIsNone(series['items'][index]['value'])
            self.assertIsNotNone(series['items'][index+1]['value'])
            self.assertEqual(series['items'][index+1]['reset_id'],'demo-counter_reset:mount-v2')

    def test_history_missing_rpc_and_outage_preserve_nulls(self):
        data=self.history(scenario='missing_rpc',worker_id='pi02').json['data']
        rtt=next(series for series in data['series'] if series['name']=='nfs.rpc.rtt')
        self.assertTrue(all(item['value'] is None for item in rtt['items']))
        data=self.history(scenario='unavailable_mount',mount_id='pi03-inputs').json['data']
        values=data['series'][0]['items']
        self.assertIsNotNone(values[0]['value']);self.assertIsNone(values[-1]['value'])

    def test_fractional_timestamps_and_scenario_lineage_remain_distinct(self):
        start=nfs_views.stamp(AT-30+.125);end=nfs_views.stamp(AT+.125)
        data=self.history(**{'from':start,'to':end}).json['data']
        latest=data['series'][0]['items'][-1]
        self.assertEqual(latest['sample_at'],end)
        self.assertIn('.125000Z',latest['input_sample_ids'][0])
        healthy=self.get(mount_id='pi01-inputs').json['data']['mounts'][0]
        slow=self.get(mount_id='pi01-inputs',scenario='slow_server').json['data']['mounts'][0]
        self.assertNotEqual(healthy['counter_epoch'],slow['counter_epoch'])
        self.assertNotEqual(healthy['metrics']['nfs.read.payload_rate']['input_sample_ids'],slow['metrics']['nfs.read.payload_rate']['input_sample_ids'])

    def test_request_bounds_and_unknown_filters(self):
        for args in [{'scenario':'bad'},{'worker_id':'pi99'},{'mount_id':'/etc/passwd'},{'state':'healthy'},
                     {'step_seconds':'0'},{'step_seconds':'9'*5000},{'url':'http://pi01'}]:
            with self.subTest(args=args):self.assertEqual(self.get(**args).status_code,400)
        self.assertEqual(self.get('/history').status_code,400)
        self.assertEqual(self.history(**{'from':demo.stamp(AT-86400),'step_seconds':'5'}).status_code,400)
        self.assertEqual(self.history(**{'from':demo.stamp(AT-90000),'step_seconds':'300'}).status_code,400)
        self.assertEqual(self.get('/schema',extra='bad').status_code,400)
        self.assertEqual(self.client.get(self.prefix+'/admin/nfs?scenario=healthy&scenario=healthy').status_code,400)

    def test_schema_no_live_collector_and_no_outbound_io(self):
        schema=self.get('/schema').json['data']
        self.assertFalse(schema['live_collector_available'])
        self.assertEqual(schema['scope'],'client_mount')
        with patch.object(socket.socket,'connect',side_effect=AssertionError('No network')),patch('sqlite3.connect',side_effect=AssertionError('No DB read')):
            self.assertEqual(self.get().status_code,200)
            self.assertEqual(self.history().status_code,200)


if __name__=='__main__':unittest.main()
