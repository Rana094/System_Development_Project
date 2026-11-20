from dataclasses import replace
from pathlib import Path
import json
import socket
import sys
import tempfile
import unittest
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'backend'))
from monitoring import create_app,demo,job_views
from monitoring.job_demo import DemoJobMonitoringAdapter,DemoSchedulerDecisionAdapter,SCENARIOS
from monitoring.job_schema import JobMonitoringAdapter,SchedulerDecisionAdapter,TrainingPoint
AT=1795000000
STUDENT={'role':'student','owner':'demo-student'};PEER={'role':'student','owner':'demo-peer'};ADMIN={'role':'admin','owner':'demo-admin'}

class JobModelTests(unittest.TestCase):
    def setUp(self):self.jobs=DemoJobMonitoringAdapter().snapshot(AT);self.single,self.ddp=self.jobs[:2]
    def test_protocols_and_deterministic_sources(self):
        self.assertIsInstance(DemoJobMonitoringAdapter(),JobMonitoringAdapter);self.assertIsInstance(DemoSchedulerDecisionAdapter(),SchedulerDecisionAdapter)
        self.assertEqual(self.jobs,DemoJobMonitoringAdapter().snapshot(AT))
        self.assertEqual(DemoSchedulerDecisionAdapter().snapshot(AT),DemoSchedulerDecisionAdapter().snapshot(AT))
    def test_ownership_before_counts_and_details(self):
        self.assertEqual([job.id for job in job_views.visible_jobs(STUDENT,'standard',AT)],['demo-job-101','demo-job-103','demo-job-105'])
        self.assertEqual(len(job_views.visible_jobs(PEER,'standard',AT)),3)
        self.assertEqual(len(job_views.visible_jobs(ADMIN,'standard',AT)),6)
    def test_detail_progress_attempts_and_worker_allocation(self):
        single=job_views.detail(self.single,AT)
        self.assertEqual((single['world_size'],single['global_step'],single['completed_epochs'],single['progress_percent']),(1,240,4,40))
        self.assertEqual([row['number'] for row in single['attempts']],[1,2])
        queued=job_views.detail(self.jobs[2],AT);self.assertEqual(queued['workers'],[]);self.assertIsNone(queued['progress_percent'])
        completed=job_views.detail(self.jobs[4],AT);self.assertEqual(completed['progress_percent'],100);self.assertEqual(completed['allocation_state'],'historical')
    def test_ddp_mapping_and_missing_synchronization(self):
        detail=job_views.detail(self.ddp,AT)
        ranks=detail['attempts'][0]['ranks'];self.assertEqual([(r['rank'],r['worker_id']) for r in ranks],[(0,'pi02'),(1,'pi01'),(2,'pi03')])
        self.assertFalse(ranks[2]['instrumented']);self.assertTrue(all(row['value'] is None for row in detail['synchronization_metrics']))
        shuffled=replace(self.ddp,attempts=(replace(self.ddp.attempts[0],ranks=tuple(reversed(self.ddp.attempts[0].ranks))),))
        self.assertEqual(job_views.summary(shuffled,AT)['global_step'],160)
    def test_rank_scope_and_full_coverage_required_for_ddp_throughput(self):
        group=job_views.history(self.ddp,1,None,AT)
        self.assertTrue(all(item['value'] is None for item in group['series'][-1]['items']))
        self.assertEqual(group['series'][-1]['items'][-1]['dimensions']['covered_ranks'],2)
        rank=job_views.history(self.ddp,1,1,AT);self.assertGreater(rank['series'][-1]['items'][-1]['value'],0)
        for series in rank['series']:
            self.assertEqual(series['items'][-1]['dimensions']['rank'],1)
            self.assertEqual(series['items'][-1]['entity_id'],'demo-job-102:a1:r1')
        missing=job_views.history(self.ddp,1,2,AT);self.assertTrue(all(item['value'] is None for series in missing['series'] for item in series['items']))
        attempt=self.ddp.attempts[0]
        complete=replace(self.ddp,attempts=(replace(attempt,ranks=attempt.ranks[:2]+(replace(attempt.ranks[2],instrumented=True,points=attempt.ranks[0].points),)),))
        total=job_views.history(complete,1,None,AT)['series'][-1]['items'][-1]
        self.assertAlmostEqual(total['value'],3*rank['series'][-1]['items'][-1]['value'])
        self.assertEqual(total['dimensions']['covered_ranks'],3)
    def test_counter_elapsed_resets_missing_gaps_and_zero(self):
        a=TrainingPoint(10,0,100,1,50);b=TrainingPoint(12.5,1,225,.9,51)
        self.assertEqual(job_views.throughput(a,b),(50,[]))
        for previous,current,flag in ((None,b,'no_baseline'),(b,a,'non_increasing_timestamp'),(a,replace(b,observed_at=400),'sampling_gap'),(a,replace(b,processed_samples=99),'counter_reset'),(a,replace(b,processed_samples=None),'instrumentation_missing')):
            value,flags=job_views.throughput(previous,current);self.assertIsNone(value);self.assertIn(flag,flags)
        self.assertEqual(job_views.throughput(a,replace(b,processed_samples=100)),(0,[]))
    def test_attempt_histories_never_join_and_epoch_units(self):
        first=job_views.history(self.single,1,None,AT);second=job_views.history(self.single,2,None,AT)
        self.assertEqual(first['series'][0]['items'][-1]['value'],100);self.assertEqual(second['series'][0]['items'][0]['value'],80)
        self.assertIsNone(second['series'][-1]['items'][0]['value'])
        self.assertEqual(second['series'][1]['items'][-1]['value'],4)
        self.assertEqual(second['series'][1]['items'][-1]['calculation'],'derived')
        self.assertIn('.250000Z',second['series'][0]['items'][1]['sample_at'])
    def test_checkpoint_commit_requires_complete_rank_group(self):
        records=job_views.checkpoints(self.ddp);self.assertTrue(records[0]['recoverable_group']);self.assertFalse(records[1]['recoverable_group'])
        self.assertEqual(records[1]['acknowledged_ranks'],[0,1])
        with self.assertRaises(ValueError):replace(self.ddp.checkpoints[1],state='committed')
        self.assertEqual([row['global_step'] for row in job_views.checkpoints(self.single)],[80,160,240])
    def test_recovery_copy_is_not_confirmation_or_physical_fault_time(self):
        recovery=job_views.recovery(self.single);self.assertEqual(recovery['status'],'confirmed_resume')
        self.assertEqual(recovery['resume_latency_seconds'],100);self.assertIsNone(recovery['fault_to_detection_seconds'])
        copied=replace(self.single,events=tuple(item for item in self.single.events if item.kind not in ('training_state_restored','training_resumed')))
        result=job_views.recovery(copied);self.assertEqual(result['status'],'not_recorded');self.assertIsNone(result['resume_latency_seconds'])
    def test_missing_training_telemetry_is_null_not_zero(self):
        single=DemoJobMonitoringAdapter('missing_training_metrics').snapshot(AT)[0]
        self.assertIsNone(job_views.detail(single,AT)['progress_percent'])
        history=job_views.history(single,2,None,AT)
        self.assertTrue(all(item['value'] is None for series in history['series'] for item in series['items']))
    def test_recorded_scheduler_estimates_and_missing_reasons(self):
        rows=job_views.decisions('standard',AT);byid={row['id']:row for row in rows}
        self.assertEqual(byid['decision-102']['selected_workers'],['pi02','pi01','pi03'])
        self.assertEqual(byid['decision-102']['selected_remote_bytes_estimate'],504000000)
        self.assertEqual(byid['decision-103']['selected_workers'],[])
        missing=byid['decision-104'];self.assertIsNone(missing['recorded_reasons']);self.assertIsNone(missing['candidates']);self.assertIsNone(missing['selected_workers'])
        self.assertTrue(all(row['recorded_reasons'] is None for row in job_views.decisions('missing_scheduler_information',AT)))
    def test_schema_rejects_invalid_rank_checkpoint_metric_and_decision(self):
        attempt=self.ddp.attempts[0]
        for call in (lambda:replace(attempt,ranks=attempt.ranks[:2]),lambda:replace(attempt,ranks=(attempt.ranks[0],attempt.ranks[0],attempt.ranks[2])),
            lambda:replace(attempt.ranks[2],points=attempt.ranks[0].points),lambda:TrainingPoint(AT,True,0,1,50),lambda:TrainingPoint(AT,0,0,float('nan'),50),
            lambda:TrainingPoint(AT,0,0,1,101),lambda:replace(self.single,checkpoints=(replace(self.single.checkpoints[0],attempt=4),)),
            lambda:replace(DemoSchedulerDecisionAdapter().snapshot(AT)[0],selected_workers=('pi01','pi01'))):
            with self.assertRaises(ValueError):call()

class JobApiTests(unittest.TestCase):
    def setUp(self):
        (ROOT/'var/tests').mkdir(parents=True,exist_ok=True);self.tmp=tempfile.TemporaryDirectory(dir=ROOT/'var/tests');self.addCleanup(self.tmp.cleanup)
        self.values={'TESTING':True,'MONITORING_DATABASE':str(Path(self.tmp.name)/'jobs.sqlite3')};self.app=create_app(self.values);self.client=self.app.test_client();self.prefix='/api/monitoring/v1'
        clock=patch.object(demo.time,'time',return_value=AT);clock.start();self.addCleanup(clock.stop)
        self.client.get(self.prefix+'/auth/session')
    def get(self,path,**query):return self.client.get(self.prefix+path,query_string=query)
    def admin(self):
        csrf=self.get('/auth/session').json['data']['csrf'];self.client.post(self.prefix+'/auth/login',json={'identity':'demo-admin'},headers={'X-CSRF-Token':csrf})
    def test_list_filters_counts_and_empty_results(self):
        data=self.get('/jobs').json['data'];self.assertEqual(data['total_visible'],3);self.assertEqual(data['status_counts'],{'RUNNING':1,'QUEUED':1,'COMPLETED':1,'FAILED':0})
        self.assertEqual([row['id'] for row in self.get('/jobs',status='RUNNING').json['data']['items']],['demo-job-101'])
        self.assertEqual(self.get('/jobs',execution='ddp').json['data']['items'],[])
        self.assertEqual(self.get('/jobs',worker_id='pi02').json['data']['items'][0]['id'],'demo-job-105')
        self.assertTrue(self.get('/jobs',limit='1').json['meta']['partial'])
        self.admin();self.assertEqual(self.get('/jobs',execution='ddp').json['data']['filtered_count'],2)
    def test_all_job_subroutes_apply_owner_check_and_anonymous_denial(self):
        for suffix in ('','/history','/checkpoints','/events','/logs'):
            self.assertEqual(self.get('/jobs/demo-job-102'+suffix).status_code,404)
            self.assertEqual(self.app.test_client().get(self.prefix+'/jobs/demo-job-101'+suffix).status_code,401)
        self.assertEqual(self.get('/jobs/unknown').status_code,404)
    def test_detail_history_checkpoint_and_logs_agree_on_snapshot(self):
        detail=self.get('/jobs/demo-job-101').json['data'];at=detail['snapshot_at']
        history=self.get('/jobs/demo-job-101/history',at=at,attempt='2').json['data']
        self.assertEqual(history['snapshot_at'],at);self.assertEqual(history['series'][0]['items'][-1]['value'],detail['job']['global_step'])
        self.assertEqual(self.get('/jobs/demo-job-101/checkpoints',at=at).json['data']['items'],detail['job']['checkpoints'])
        self.assertEqual(self.get('/jobs/demo-job-101/events',at=at).json['data']['items'],detail['job']['recovery']['items'])
        logs=self.get('/jobs/demo-job-101/logs',at=at,attempt='1',level='ERROR',rank='0',limit='1').json['data']
        self.assertEqual(len(logs['items']),1);self.assertEqual(logs['items'][0]['attempt'],1)
        self.assertTrue(self.get('/jobs/demo-job-101/logs',limit='1').json['data']['truncated'])
    def test_ddp_rank_and_attempt_validation(self):
        self.admin();response=self.get('/jobs/demo-job-102/history',rank='2');self.assertEqual(response.status_code,200)
        self.assertTrue(all(item['value'] is None for row in response.json['data']['series'] for item in row['items']))
        for path,args in (('/jobs/demo-job-101/history',{'rank':'1'}),('/jobs/demo-job-101/history',{'attempt':'5'}),('/jobs/demo-job-101/logs',{'rank':'2'}),('/jobs/demo-job-103/history',{})):
            self.assertEqual(self.get(path,**args).status_code,400)
        self.assertEqual(self.get('/jobs/demo-job-103/logs').json['data']['items'],[])
    def test_scheduler_admin_and_missing_information(self):
        path='/admin/scheduler/decisions';self.assertEqual(self.get(path).status_code,403);self.admin()
        data=self.get(path,job_id='demo-job-102').json['data'];self.assertEqual(len(data['items']),1)
        detail=self.get(path+'/decision-104').json['data']['decision'];self.assertIsNone(detail['recorded_reasons']);self.assertIsNone(detail['candidates'])
        self.assertEqual(self.get(path+'/unknown').status_code,404)
        self.assertTrue(self.get(path,scenario='missing_scheduler_information').json['meta']['partial'])
    def test_source_outages_and_no_live_adapter_or_original_io(self):
        self.assertEqual(self.get('/jobs',scenario='job_source_unavailable').status_code,503);self.admin()
        self.assertEqual(self.get('/admin/scheduler/decisions',scenario='scheduler_source_unavailable').status_code,503)
        self.assertEqual(self.get('/jobs',scenario='scheduler_source_unavailable').status_code,200)
        live=create_app({**self.values,'MONITORING_MODE':'live','MONITORING_DATABASE':str(Path(self.tmp.name)/'live.sqlite3')})
        with patch('monitoring.job_views.DemoJobMonitoringAdapter',side_effect=AssertionError('No live demo')),patch('monitoring.job_views.DemoSchedulerDecisionAdapter',side_effect=AssertionError('No live scheduler')):
            for path in ('/jobs','/jobs/demo-job-101','/admin/scheduler/decisions'):self.assertEqual(live.test_client().get(self.prefix+path).status_code,503)
        with patch.object(socket.socket,'connect',side_effect=AssertionError('No network')),patch('sqlite3.connect',side_effect=AssertionError('No source DB')):
            self.assertEqual(self.get('/jobs/demo-job-101').status_code,200);self.assertEqual(self.get('/admin/scheduler/decisions').status_code,200)
    def test_query_bounds_and_read_only_methods(self):
        for args in ({'owner':'demo-peer'},{'status':'BAD'},{'worker_id':'pi99'},{'execution':'BAD'},{'limit':'9'*5000},{'scenario':'bad'}):self.assertEqual(self.get('/jobs',**args).status_code,400)
        self.assertEqual(self.client.get(self.prefix+'/jobs?status=RUNNING&status=FAILED').status_code,400)
        for args in ({'rank':'-1'},{'rank':'9'*5000},{'attempt':'0'},{'from':'/etc/passwd'}):self.assertEqual(self.get('/jobs/demo-job-101/history',**args).status_code,400)
        for args in ({'level':'DEBUG'},{'limit':'201'}):self.assertEqual(self.get('/jobs/demo-job-101/logs',**args).status_code,400)
        for method in ('post','delete','put'):self.assertEqual(getattr(self.client,method)(self.prefix+'/jobs/demo-job-101').status_code,405)
        self.admin();self.assertEqual(self.get('/admin/scheduler/decisions',job_id='unknown').status_code,400)
    def test_frozen_frontend_response_contracts(self):
        path=ROOT/'frontend/src/analytics/analytics-test-fixtures.json'
        fixtures=json.loads(path.read_text())
        for scenario,fixture in fixtures.items():
            expected=[job_views.detail(job,AT) for job in DemoJobMonitoringAdapter(scenario).snapshot(AT)]
            self.assertEqual([value['job'] for value in fixture['details'].values()],expected)
            self.assertEqual(fixture['decisions']['items'],job_views.decisions(scenario,AT))

if __name__=='__main__':unittest.main()
