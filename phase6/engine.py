"""One-shot and scheduled orchestration; no Flask-owned scheduler or external service."""
import json
import random
import re
import signal
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

import requests

from recovery.assets import ROOT, content_hash, sha256
from phase5.acquisition import acquire
from phase5.revisions import compare_normalized
from phase6 import registry as source_registry
from phase6.state import State, LOCAL, Cancelled, Busy
from phase6.adapter import extract_collection, observations
from phase6.revisions import successor, save_plan
from phase6.graph import accepted_plan, verify, target
from phase6.operations import candidate, find, rehearse, backup, publish


def now_text(value):
    return datetime.fromtimestamp(value,timezone.utc).isoformat() if value else None


def backoff(attempt, random_value=None):
    jitter=random.random() if random_value is None else random_value
    return min(86400,60*2**min(attempt,10))*(0.8+0.4*jitter)


def classify(error):
    if isinstance(error,Cancelled):return 'cancelled'
    if isinstance(error,requests.RequestException):return 'source-unavailable'
    if isinstance(error,(ValueError,KeyError,IndexError)):return 'invalid-artifact-or-layout'
    return 'synchronization-failed'


def successful(state):
    state.put('lastFailure',None);state.put('retryAt',None);state.put('failureAttempts',0)


class Engine:
    def __init__(self, state=None, config=None, registry_path=source_registry.DEFAULT, *, session=None, clock=time.time, _test_adapter=None):
        self.state=state or State()
        self.config=Path(config or ROOT/'.recovery-local/primary.local.json')
        self.registry_path=Path(registry_path)
        self.registry=source_registry.load(self.registry_path)
        self.session=session
        self.clock=clock
        self.store=self.state.home/'sources';self.store.mkdir(exist_ok=True)
        if _test_adapter is not None and target(self.config)['role']!='cade-test':
            raise ValueError('Controlled synthetic adapters require the dedicated cade-test role')
        self._test_adapter=_test_adapter

    def checked_source(self, source, run):
        state=self.state;state.checkpoint(run,'acquire',source=source['id'])
        previous=next((r for r in state.rows('sources') if r['id']==source['id']),{})
        try:
            interval=self.registry['discoverySeconds'] if source['id']=='catalog' else self.registry['revisionSeconds']
            full_due=self.clock()-previous.get('lastFullContentCheck',0)>=interval
            result=acquire(source,session=self.session,store=self.store,conditional=None if full_due else previous.get('artifact'))
            if urlsplit(result.get('finalUrl',source['url'])).hostname not in self.registry['allowedHosts']:
                raise ValueError('Redirected publisher host needs registry review')
            status='unchanged' if previous.get('artifact',{}).get('sha256')==result['sha256'] else 'acquired'
            state.save('sources',source['id'],{'id':source['id'],'artifact':result,'lastAttempt':self.clock(),'lastSuccess':self.clock(),'status':status,'attempts':0,'nextRetry':None,
                'lastFullContentCheck':previous.get('lastFullContentCheck',0) if result.get('unchangedHTTP') else self.clock()})
            state.event('source-checked',source=source['id'],outcome=status,bytes=result['bytes'])
            return {**result,'status':'downloaded'}
        except Exception as error:
            attempts=previous.get('attempts',0)+1
            retry=self.clock()+backoff(attempts) if attempts<=5 else None
            state.save('sources',source['id'],{**previous,'id':source['id'],'lastAttempt':self.clock(),'attempts':attempts,'status':classify(error),'nextRetry':retry})
            raise

    def discover(self, run):
        state=self.state;state.checkpoint(run,'discover')
        if self._test_adapter is not None:return self._test_adapter.discover(self,run)
        source={'id':'catalog','url':self.registry['catalog'],'format':'html'}
        result=self.checked_source(source,run)
        text=(self.store/(result['sha256']+'.html')).read_text(encoding='utf-8',errors='replace')
        select=re.search(r'<select[^>]*name=["\']year["\'].*?</select>',text,re.S|re.I)
        years=sorted({int(y) for y in re.findall(r'<option[^>]*value=["\'](\d{4})["\']',select[0])}) if select else []
        if not years:raise ValueError('Unknown catalog layout; quarantined')
        latest=max(self.registry['sources'][0]['reportingYears'])
        newer=[y for y in years if y>latest]
        result={'listedYears':years,'newerListedYears':newer,'catalogSha256':result['sha256'],
                'outcome':'new-release-available' if newer else 'unchanged'}
        if newer:
            # A catalog year is evidence of availability, never an approved table definition.
            digest=content_hash(result)
            state.save('candidates',digest,{'hash':digest,'status':'awaiting-review','kind':'discovered-release',
                'created':self.clock(),'policy':{'reviewReasons':['new-release-source-collection-needs-owner-registration']},'discovery':result})
        state.put('lastDiscovery',self.clock());state.put('discoveryResult',result)
        return result

    def run(self, mode='dry-run', *, force_revision=False, scheduled=False):
        if mode not in ('discover','dry-run','sync'):raise ValueError('Unknown run mode')
        state=self.state
        with state.run() as run:
            if scheduled and not self.due():return {'outcome':'not-due','writes':False}
            started=self.clock();state.put('lastAttempt',started)
            try:
                discovery=self.discover(run)
                if mode=='discover':
                    state.put('lastSuccessfulCheck',self.clock())
                    state.put('status',discovery['outcome'])
                    successful(state)
                    return {'run':run,**discovery,'writes':False}
                if not force_revision and self.clock()-state.get('lastRevisionCheck',0)<self.registry['revisionSeconds']:
                    state.put('lastSuccessfulCheck',self.clock());state.put('status',discovery['outcome'])
                    successful(state)
                    return {'run':run,'outcome':discovery['outcome'],'revisionCheck':'not-due','writes':False}
                entries=self._test_adapter.acquire(self,run) if self._test_adapter is not None else [self.checked_source(source,run) for source in self.registry['sources']]
                state.checkpoint(run,'verify')
                base=accepted_plan(self.config,state.home);verify(self.config,state.home,base)
                state.checkpoint(run,'extract-normalize-validate-reconcile')
                bundle=self._test_adapter.normalize(self,entries) if self._test_adapter is not None else extract_collection(entries,self.store)
                changed_methodology=False
                if self._test_adapter is None:
                    from phase6.layout import check,methodology_changed
                    check(entries,self.store,self.registry)
                    changed_methodology=methodology_changed(base,entries)
                baseline_path=state.home/'accepted-normalized.json'
                previous=json.loads(baseline_path.read_text(encoding='utf-8')) if baseline_path.exists() else json.loads((ROOT/'.recovery-local/phase5/normalized/official.json').read_text(encoding='utf-8'))
                state.checkpoint(run,'compare-revisions')
                difference=compare_normalized(previous,bundle)
                state.put('lastRevisionCheck',self.clock());state.put('lastSuccessfulCheck',self.clock())
                if not difference['statisticalChange'] and not changed_methodology:
                    outcome='formatting-only-change' if difference['sourceOrExtractionChanged'] else 'unchanged'
                    state.put('status',outcome)
                    state.event(outcome,run=run,writes=False)
                    successful(state)
                    return {'run':run,'outcome':outcome,'writes':False,'artifacts':len(entries)}
                state.checkpoint(run,'create-candidate')
                updates,sources=self._test_adapter.project(self,base,bundle,entries) if self._test_adapter is not None else observations(base,bundle,entries,self.registry)
                plan,policy=successor(base,updates,sources,registry_hash=source_registry.fingerprint(self.registry),synthetic=self._test_adapter is not None)
                if changed_methodology:policy['reviewReasons'].append('methodology-definition-change')
                if not policy['changedValues'] and not policy['addedObservations'] and not policy['reviewReasons']:
                    # A commit can succeed immediately before a journal acknowledgement
                    # is interrupted. The accepted graph wins over stale local checkpoints.
                    state.put('status','unchanged');successful(state)
                    for committed in state.rows('candidates'):
                        if committed['hash']==base['planSha256'] and committed.get('revision')==base['modernRevisionId'] and committed['status']!='published':
                            committed.update(status='published',publicationAcknowledgementRecovered=True)
                            state.save('candidates',committed['hash'],committed)
                            state.event('committed-publication-recovered',hash=committed['hash'],revision=base['modernRevisionId'])
                    state.event('accepted-statistics-unchanged',run=run,revision=base['modernRevisionId'],writes=False)
                    return {'run':run,'outcome':'unchanged','writes':False,'acceptedSnapshotReconciled':True}
                artifacts=[{'path':str(self.store/(s['sha256']+'.'+s['format'])),'sha256':s['sha256']} for s in entries]
                artifacts.append({'path':str(self.registry_path),'sha256':sha256(self.registry_path)})
                row=candidate(state,plan,base,policy,artifacts=artifacts,registry_hash=source_registry.fingerprint(self.registry))
                normalized=state.home/'normalized';normalized.mkdir(exist_ok=True)
                normalized_path=normalized/(row['hash']+'.json')
                normalized_bytes=(json.dumps(bundle,sort_keys=True)+'\n').encode('utf-8')
                if normalized_path.exists():
                    if normalized_path.read_bytes()!=normalized_bytes:raise ValueError('Immutable normalized candidate changed')
                else:
                    with normalized_path.open('xb') as stream:stream.write(normalized_bytes)
                row['normalizedPath']=str(normalized_path)
                if not any(a['path']==str(normalized_path) for a in row['artifacts']):
                    row['artifacts'].append({'path':str(normalized_path),'sha256':sha256(normalized_path)})
                state.save('candidates',row['hash'],row)
                state.put('status',row['status'])
                if mode=='sync' and row['status']=='validated':
                    result=self.apply(row['hash'],run=run)
                    successful(state)
                    return result
                successful(state)
                return {'run':run,'outcome':row['status'],'candidateHash':row['hash'],'writes':False,'changedCells':len(difference['changedCells'])}
            except Exception as error:
                kind=classify(error);attempts=state.get('failureAttempts',0)+1
                if kind=='invalid-artifact-or-layout':
                    digest=content_hash({'registry':source_registry.fingerprint(self.registry),'artifacts':[r.get('artifact',{}).get('sha256') for r in state.rows('sources')]})
                    state.save('candidates',digest,{'hash':digest,'kind':'invalid-source','status':'quarantined','created':self.clock(),'policy':{'reviewReasons':['unknown-layout-or-invalid-evidence']}})
                state.put('lastFailure',kind);state.put('status',kind);state.put('failureAttempts',attempts)
                state.put('retryAt',self.clock()+backoff(attempts) if attempts<=5 else None)
                state.event('run-failed',run=run,classification=kind,errorType=type(error).__name__)
                raise
            finally:
                state.put('nextCheck',self.clock()+self.registry['discoverySeconds'])

    def apply(self, digest, *, run=None):
        if run is None:
            with self.state.run() as identifier:return self.apply(digest,run=identifier)
        state=self.state;row=find(state,digest)
        if row['status']=='published':return publish(state,digest,self.config)
        if row['status']!='validated':raise ValueError('Candidate is not approved for publication')
        if target(self.config)['role']=='primary' and not state.get('automaticPublication',False):
            raise ValueError('Primary writes disabled; explicitly enable approved publication policy')
        base=accepted_plan(self.config,state.home)
        state.checkpoint(run,'rehearse',hash=digest)
        rehearsal=ROOT/'.recovery-local/cade-rehearsal.local.json'
        rehearse(state,digest,rehearsal,base)
        state.checkpoint(run,'backup',hash=digest)
        record=backup(state,self.config,base)
        row=find(state,digest);row['backup']=record;state.save('candidates',digest,row)
        state.checkpoint(run,'publish',hash=digest)
        result=publish(state,digest,self.config)
        state.checkpoint(run,'verify',hash=digest)
        row=find(state,digest)
        if row.get('normalizedPath'):
            (state.home/'accepted-normalized.json').write_bytes(Path(row['normalizedPath']).read_bytes())
        state.put('status','operational')
        return {'run':run,'outcome':'published',**result}

    def due(self):
        retry=self.state.get('retryAt')
        return self.clock()>=(retry if retry is not None else self.state.get('nextCheck',0))

    def tick(self):
        if not self.state.get('schedulingEnabled',False) or self.state.get('emergencyStop',False):return {'outcome':'automation-disabled'}
        if not self.due():return {'outcome':'not-due'}
        return self.run('sync' if self.state.get('automaticPublication',False) else 'dry-run',scheduled=True,force_revision=bool(self.state.get('lastFailure')))

    def tick_demographic(self):
        if not self.state.get('schedulingEnabled',False) or self.state.get('emergencyStop',False):return {'outcome':'automation-disabled'}
        if not self.state.get('demographicEnabled',False):return {'outcome':'demographic-disabled'}
        from phase7.cade_demographic import check_demographic_sources
        return check_demographic_sources(self.state,config_path=self.config,session=self.session,clock=self.clock)


def status(home=LOCAL):
    """Public allowlist; reading absent state does not create a scheduler/database."""
    path=Path(home)/'cade.sqlite3'
    defaults={'state':'automation-disabled','workerStatus':'stopped','automaticPublicationEnabled':False,
        'lastAttemptedSourceCheck':None,'lastSuccessfulSourceCheck':None,'lastSuccessfulIngestion':None,
        'lastAcceptedPublication':None,'nextScheduledCheck':None,'pendingReviewCount':0,'lastFailureClassification':None,
        'sourceAvailability':[],'currentStage':None}
    if not path.exists():return defaults
    try:
        state=State(home)
        history=state.history(1)
        beat=state.get('workerHeartbeat',0)
        crime_sources=[r for r in state.rows('sources') if not str(r.get('id','')).startswith('demo:')]
        crime_candidates=[r for r in state.rows('candidates') if r.get('kind') not in ('demographic-projection','invalid-demographic-source')]
        defaults.update(state=state.get('status','automation-disabled') if state.get('schedulingEnabled',False) else 'automation-disabled',
            workerStatus='running' if state.get('workerPid') and time.time()-beat<90 else 'stopped',automaticPublicationEnabled=state.get('automaticPublication',False),
            lastAttemptedSourceCheck=now_text(state.get('lastAttempt')),lastSuccessfulSourceCheck=now_text(state.get('lastSuccessfulCheck')),
            lastSuccessfulIngestion=now_text(state.get('lastIngestion')),lastAcceptedPublication=now_text(state.get('lastPublication')),
            nextScheduledCheck=now_text(state.get('retryAt') or state.get('nextCheck')) if state.get('schedulingEnabled',False) and not state.get('emergencyStop',False) else None,
            pendingReviewCount=sum(r['status']=='awaiting-review' for r in crime_candidates),
            lastFailureClassification=state.get('lastFailure'),sourceAvailability=[{'id':r['id'],'status':r['status']} for r in crime_sources],
            currentStage=history[0]['stage'] if history and history[0]['finished'] is None else None)
        paused=not state.get('schedulingEnabled',False) or state.get('emergencyStop',False) or state.get('cancel',False)
        defaults['pendingReviewCount']=sum(r['status'] in ('awaiting-review','quarantined') for r in crime_candidates)
        defaults['state']=({'unchanged':'up-to-date-with-last-verified-source','formatting-only-change':'up-to-date-with-last-verified-source',
            'validated':'new-release-available','invalid-artifact-or-layout':'synchronization-failed'}.get(defaults['state'],defaults['state']))
        if paused:
            defaults.update(state='automation-disabled',nextScheduledCheck=None,automaticPublicationEnabled=False)
        elif defaults['currentStage']:defaults['state']='checking'
        elif defaults['pendingReviewCount']:defaults['state']='awaiting-review'
        if state.get('demographicEnabled',False) or any(str(r.get('id','')).startswith('demo:') for r in state.rows('sources')):
            from phase7.cade_demographic import demographic_status
            defaults['demographic']=demographic_status(home)
    except Exception:
        defaults.update(state='synchronization-failed',lastFailureClassification='state-unavailable')
    return defaults


def worker(engine, *, once=False):
    with engine.state.worker_lock():
        return _worker(engine,once=once)


def _worker(engine, *, once=False):
    stopping=False
    def stop_signal(signum,frame):
        nonlocal stopping
        stopping=True
        engine.state.put('cancel',True)
    old_handlers={sig:signal.signal(sig,stop_signal) for sig in (signal.SIGINT,signal.SIGTERM)}
    engine.state.put('workerPid',__import__('os').getpid())
    heartbeat_stop=threading.Event()
    def heartbeat():
        while not heartbeat_stop.wait(15):
            try:engine.state.put('workerHeartbeat',time.time())
            except Exception:pass  # Public status separately reports an unreadable journal.
    heartbeat_thread=threading.Thread(target=heartbeat,name='cade-heartbeat',daemon=True)
    heartbeat_thread.start()
    try:
        while not stopping:
            engine.state.put('workerHeartbeat',time.time())
            if engine.state.get('cancel',False) or engine.state.get('emergencyStop',False):break
            try:engine.tick()
            except Busy:pass
            except Exception as error:engine.state.event('worker-run-error',classification=classify(error))
            try:engine.tick_demographic()
            except Busy:pass
            except Exception as error:engine.state.event('demographic-worker-error',classification=classify(error))
            if once:break
            for _ in range(30):
                if stopping or engine.state.get('cancel',False) or engine.state.get('emergencyStop',False):return
                time.sleep(1)
    finally:
        heartbeat_stop.set();heartbeat_thread.join(timeout=10)
        engine.state.put('workerHeartbeat',0)
        engine.state.put('workerPid',None)
        for sig,handler in old_handlers.items():signal.signal(sig,handler)
