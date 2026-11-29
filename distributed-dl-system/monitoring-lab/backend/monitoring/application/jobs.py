"""Owner-first source projections; no live jobs, checkpoints or scheduler actions."""
from .sources import SourceUnavailable
from .values import numeric,text,metric

JOB_FIELDS=('job_id','status','job_type','node_id','created_at','scheduled_at','started_at','finished_at','updated_at','retry_count','max_retries','return_code','checkpoint_updated_at','checkpoint_size_bytes','queue_reason')


class JobApplicationAdapter:
    def __init__(self,publication,owner):self.publication=publication;self.owner=owner
    def source(self):return self.publication.metadata('jobs')
    def require_jobs(self,db):
        if not db.has('jobs',{'job_id','owner','status'}):raise SourceUnavailable('OWNER_JOB_SCHEMA_UNAVAILABLE')
    def listing(self,status=None):
        source=self.source()
        if source['status']!='AVAILABLE':return dict(status='STALE',source=source,items=[])
        with self.publication.database('jobs') as db:
            self.require_jobs(db)
            where='owner=?'+(' AND status=?' if status else '')
            rows=db.rows('jobs',JOB_FIELDS,where,(self.owner,status) if status else (self.owner,),order='job_id',limit=201)
            return dict(status='AVAILABLE',source=source,items=[self.project(row,db.columns['jobs']) for row in rows[:200]],truncated=len(rows)>200,
                        owner_scope='exact_owner',note='Recorded status, not a fresh agent heartbeat. No queue position or scheduler policy recomputation.')
    def project(self,row,columns):
        output={key:row[key] if text(row[key],128) is not None else None for key in ('job_id','status','job_type','node_id')}
        output['missing_fields']=[key for key in JOB_FIELDS if key not in columns]
        for key in ('created_at','scheduled_at','started_at','finished_at','updated_at'):
            output[key]=row[key] if numeric(row[key],maximum=253402300799) else None
        for key in ('retry_count','max_retries','return_code','checkpoint_size_bytes'):
            value=row[key];output[key]=value if type(value) is int and abs(value)<=2**53-1 else None
        output['record_status']='PARTIAL_RECORD' if output['missing_fields'] or output['status'] is None else 'AVAILABLE'
        output['origin']='actual';return output
    def owned(self,db,job_id):
        self.require_jobs(db)
        rows=db.rows('jobs',(*JOB_FIELDS,'owner'),'job_id=?',(job_id,),limit=2)
        return rows[0] if len(rows)==1 and rows[0]['owner']==self.owner else None
    def detail(self,job_id,section='detail'):
        source=self.source()
        if source['status']!='AVAILABLE':raise SourceUnavailable('STALE_JOB_SNAPSHOT')
        with self.publication.database('jobs') as db:
            row=self.owned(db,job_id)
            if row is None:return None
            result=dict(status='AVAILABLE',source=source,job=self.project(row,db.columns['jobs']))
            if section=='detail':
                result['attempts']=self.child(db,'job_attempts',('attempt_id','attempt_number','node_id','status','started_at','finished_at','return_code'),job_id)
                result['ranks']=self.child(db,'job_ranks',('retry_count','rank','node_id','status','started_at'),job_id)
                result['queue_reason_status']='NOT_INSTRUMENTED' if 'queue_reason' not in db.columns['jobs'] else 'RECORDED_WHEN_PRESENT'
                result['queue_reason']=text(row['queue_reason'],300)  # Recorded text only, never a decision trace.
            if section in ('checkpoints','history'):
                result.update(self.checkpoints(db,job_id))
            if section=='recovery':result.update(self.recovery(db,job_id))
            if section=='scheduler':result.update(self.scheduler())
            return result
    def child(self,db,table,fields,job_id):
        if not db.has(table,{'job_id'}):return dict(status='NOT_INSTRUMENTED',items=[])
        rows=db.rows(table,fields,'job_id=? AND EXISTS(SELECT 1 FROM jobs j WHERE j.job_id=? AND j.owner=?)',(job_id,job_id,self.owner),limit=201)
        safe=[]
        for row in rows[:200]:
            safe.append({key:value if isinstance(value,str) and text(value,128) is not None or numeric(value) else None for key,value in row.items()})
        return dict(status='AVAILABLE',items=safe,truncated=len(rows)>200,missing_fields=sorted(set(fields)-db.columns[table]))
    def checkpoints(self,db,job_id):
        fields=('publication_id','retry_count','attempt_id','worker_id','kind','size_bytes','phase','global_step','completed','created_at_ns','updated_at_ns')
        if not db.has('hybrid_checkpoint_publications',{'owner','job_id','publication_id','phase'}):
            return dict(checkpoints=dict(status='NOT_INSTRUMENTED',items=[],note='Legacy path/size fields alone do not establish committed checkpoint/training metadata. No pickle or payload read.'))
        rows=db.rows('hybrid_checkpoint_publications',fields,'job_id=? AND owner=? AND EXISTS(SELECT 1 FROM jobs j WHERE j.job_id=? AND j.owner=?)',(job_id,self.owner,job_id,self.owner),limit=201)
        items=[]
        for row in rows[:200]:
            item={key:text(row[key],128) for key in ('publication_id','worker_id','kind','phase')}
            for key in ('retry_count','attempt_id','size_bytes','global_step','completed'):item[key]=row[key] if numeric(row[key],integer=True) else None
            for key in ('created_at_ns','updated_at_ns'):item[key[:-3]]=row[key]/1e9 if numeric(row[key],integer=True,maximum=2**63-1) else None
            item['recorded_committed']=item['phase']=='COMMITTED';item['trainer_restored']=None
            item['note']='Journal state only; committed publication is not a trainer restore or per-rank instrumentation.'
            items.append(item)
        items.sort(key=lambda row:row['created_at'] or 0)
        return dict(checkpoints=dict(status='AVAILABLE',items=items,truncated=len(rows)>200))
    def recovery(self,db,job_id):
        if not db.has('recovery_events',{'job_id','event_type','event_time'}):return dict(events=dict(status='NOT_INSTRUMENTED',items=[]))
        # Do not parse/expose arbitrary details_json:may contain lease tokens, paths or user data.
        rows=db.rows('recovery_events',('id','event_type','node_id','event_time'),'job_id=? AND EXISTS(SELECT 1 FROM jobs j WHERE j.job_id=? AND j.owner=?)',(job_id,job_id,self.owner),order='event_time DESC',limit=201)
        items=[dict(id=row['id'] if numeric(row['id'],integer=True) else None,kind=text(row['event_type'],80),worker_id=text(row['node_id'],80),observed_at=row['event_time'] if numeric(row['event_time'],maximum=253402300799) else None,origin='actual') for row in rows[:200]]
        return dict(events=dict(status='AVAILABLE',items=items,truncated=len(rows)>200,note='Recorded event labels only. No physical failure/power state or automatic copy-to-restore inference.'))
    def scheduler(self):
        return dict(decisions=dict(status='NOT_INSTRUMENTED',items=[],reason='No durable owner/job-bound scheduler trace in inspected application schemas; global opt-in diagnostics cannot be attributed to this job.'),
                    reasons=metric(reason='Recorded job queue_reason is not a scheduler decision explanation.'),
                    synchronization_seconds=metric(unit='seconds',reason='No synchronization timing instrumentation.'))
