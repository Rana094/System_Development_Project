"""Explicitly published, owner-bound JSON/epoch records; never arbitrary job paths."""
import re
from .sources import MAX_JSON,SourceUnavailable,strict_json
from .values import metric,numeric

KINDS={'example-summary','system-timing','reference-epoch-log'}
SUMMARY_PROFILES={'classification-v1','ddp-classification-v1','scheduling-v1','checkpoint-example-v1'}
EPOCH=re.compile(r'^\[Worker (\d{1,5})\] Epoch (\d{1,8})/(\d{1,8}) \| Loss: (\d+(?:\.\d+)?) \| Acc: (\d+(?:\.\d+)?)%$')


class TrainingArtifactAdapter:
    def __init__(self,publication):self.publication=publication
    def snapshot(self,owner,job_id,recorded_ranks):
        rows=[r for r in self.publication.artifacts if type(r) is dict and r.get('owner')==owner and r.get('job_id')==job_id]
        if len(rows)>16:raise SourceUnavailable('JOB_ARTIFACT_LIMIT')
        summaries=[];timings=[];history=[];issues=[]
        for index,row in enumerate(rows):
            # Catalog descriptor fields are trusted operator configuration, never request paths.
            try:
                self.publication.validate_descriptor(row)
                if set(row)-{'owner','job_id','kind','profile','rank','path','sha256','captured_at'} or row.get('kind') not in KINDS:raise SourceUnavailable('UNSUPPORTED_ARTIFACT')
                if self.publication.now-row['captured_at']>self.publication.config.max_age_seconds:
                    issues.append(dict(index=index,status='STALE',captured_at=row['captured_at']));continue
                raw=self.publication.read(row,MAX_JSON)
                rank=row.get('rank')
                if rank is not None and (not numeric(rank,integer=True,maximum=65535) or rank not in recorded_ranks):raise SourceUnavailable('RANK_MAPPING_UNAVAILABLE')
                if row['kind']=='reference-epoch-log':
                    if row.get('profile')!='tiny-cnn-epoch-v1' or rank is None:raise SourceUnavailable('UNSUPPORTED_ARTIFACT')
                    points=self.epochs(raw,rank)
                    history.append(dict(rank=rank,attempt=None,status='AVAILABLE' if points else 'NOT_INSTRUMENTED',points=points,captured_at=row['captured_at'],origin='actual',
                                        clock='epoch_order_only',note='Published single rank log; no sample timestamps or attempt identity. Never joined across files.'))
                    continue
                data=strict_json(raw)
                if type(data) is not dict or data.get('job_id')!=job_id:raise SourceUnavailable('ARTIFACT_JOB_MISMATCH')
                if row['kind']=='example-summary':
                    if row.get('profile') not in SUMMARY_PROFILES:raise SourceUnavailable('UNSUPPORTED_SUMMARY_PROFILE')
                    if row['profile']=='ddp-classification-v1' and (rank is None or data.get('rank')!=rank or not numeric(data.get('world_size'),integer=True,maximum=65536) or data['world_size']<=rank):raise SourceUnavailable('RANK_MAPPING_UNAVAILABLE')
                    if row['profile']!='ddp-classification-v1' and (rank is not None or data.get('rank') is not None):raise SourceUnavailable('SUMMARY_SCOPE_MISMATCH')
                    summaries.append(self.summary(data,row))
                else:
                    if row.get('profile')!='job-timing-v1' or data.get('schema_version')!=1 or data.get('units')!='seconds' or rank is not None:raise SourceUnavailable('UNSUPPORTED_TIMING_PROFILE')
                    keys=('preparation_and_initial_queue_seconds','full_training_wall_seconds','submission_to_completion_seconds','final_attempt_training_loop_seconds','final_attempt_training_program_seconds')
                    timings.append(dict(captured_at=row['captured_at'],origin='actual',values={key:self.value(data,key,'seconds') for key in keys},
                                        note='Recorded system-timing report; final-attempt DDP durations use slowest rank, never summed. Not recomputed.'))
            except SourceUnavailable as error:issues.append(dict(index=index,status='UNAVAILABLE',reason=error.code))
            except (ValueError,UnicodeError,OverflowError,RecursionError):issues.append(dict(index=index,status='UNAVAILABLE',reason='INVALID_ARTIFACT_RECORD'))
        return dict(origin='actual',status='PARTIAL_RECORD' if issues else 'AVAILABLE' if rows else 'NOT_INSTRUMENTED',summaries=summaries,timings=timings,
                    history=dict(status='AVAILABLE' if any(h['points'] for h in history) else 'NOT_INSTRUMENTED',series=history,
                                 timestamp_status='NOT_INSTRUMENTED',attempt_status='NOT_INSTRUMENTED'),issues=issues,
                    synchronization_seconds=metric(unit='seconds',reason='No synchronization latency instrumentation; a synchronized boolean is not latency.'),
                    note='Final summaries are not time-series history. No inferred samples, timestamps, global throughput or failed-attempt join.')
    @staticmethod
    def value(data,key,unit,integer=False,maximum=2**53-1):
        if key not in data or data[key] is None:return metric(unit=unit)
        value=data[key]
        return metric(value,unit) if numeric(value,integer=integer,maximum=maximum) else metric(unit=unit,status='INVALID_RECORD')
    def summary(self,data,row):
        accuracy=self.value(data,'training_accuracy','fraction',maximum=1)
        if accuracy['value'] is not None:accuracy=metric(accuracy['value']*100,'percent')
        else:accuracy['unit']='percent'
        timing=data.get('timing');timing=timing if type(timing) is dict and timing.get('scope')=='final_attempt' else {}
        result=dict(origin='actual',profile=row['profile'],rank=row.get('rank'),attempt=None,captured_at=row['captured_at'],scope='published_final_summary',
                    final_loss=self.value(data,'final_loss','loss'),final_mse=self.value(data,'final_mse','squared_error') if row['profile']=='checkpoint-example-v1' else metric(unit='squared_error'),training_steps=self.value(data,'training_steps','steps',True),accuracy_percent=accuracy,
                    loop_seconds=self.value(timing,'training_loop_seconds','seconds'),program_seconds=self.value(timing,'training_program_seconds','seconds'),
                    samples_per_second=metric(unit='samples/second'),world_size=data.get('world_size') if numeric(data.get('world_size'),integer=True,maximum=65536) else None)
        # This original DDP example explicitly records per-rank sample counts and loop duration.
        samples=data.get('samples_processed_per_rank');duration=result['loop_seconds']['value']
        if row['profile']=='ddp-classification-v1' and numeric(samples,integer=True) and duration is not None and duration>0:
            rate=samples/duration
            if numeric(rate):result['samples_per_second']=dict(metric(rate,'samples/second'),method='derived',scope='published_rank_final_loop',formula='samples_processed_per_rank / timing.training_loop_seconds')
        return result
    @staticmethod
    def epochs(raw,rank):
        points=[];previous=0;total=None
        for line in raw.decode('utf-8').splitlines():
            found=EPOCH.fullmatch(line)
            if found is None:continue  # Nonmetric text is never returned.
            worker,epoch,epochs=int(found[1]),int(found[2]),int(found[3]);loss=float(found[4]);accuracy=float(found[5])
            if worker!=rank or epoch<=previous or epoch>epochs or total is not None and total!=epochs or not numeric(loss) or not numeric(accuracy,maximum=100):raise SourceUnavailable('AMBIGUOUS_EPOCH_LOG')
            total=epochs;previous=epoch
            if len(points)>=1000:raise SourceUnavailable('HISTORY_SAMPLE_LIMIT')
            points.append(dict(epoch=epoch,total_epochs=epochs,loss=loss,accuracy_percent=accuracy,sampled_at=None,global_step=None))
        return points
