import copy
import json
import subprocess
import sys
import time
from pathlib import Path

import pytest
import requests

from phase6.state import State,Busy,Cancelled
from phase6.engine import Engine,backoff,status,worker,classify
from phase6.registry import load,DEFAULT
from phase6.pagination import pages,CRIME_PAGE,CRIME_COUNT,POPULATION_PAGE,POPULATION_COUNT
from phase4.reader import TemporalReader
from phase5.acquisition import acquire


def test_registry_is_reviewed():
    registry=load()
    assert registry['coverage']==36 and registry['discoverySeconds']==86400 and registry['revisionSeconds']==604800


@pytest.mark.parametrize('field,value',[('version',2),('adapter','unknown'),('coverage',35),('classification','invented'),('discoverySeconds',1)])
def test_unknown_registry_quarantined(tmp_path,field,value):
    registry=load();registry[field]=value
    path=tmp_path/'registry.json';path.write_text(json.dumps(registry))
    with pytest.raises(ValueError):load(path)


def test_registry_rejects_duplicate_and_untrusted_source(tmp_path):
    for mode in ('duplicate','publisher','host','period'):
        registry=load()
        if mode=='duplicate':registry['sources'].append(registry['sources'][0])
        if mode=='publisher':registry['sources'][0]['publisher']='Unreviewed publisher'
        if mode=='host':registry['sources'][0]['url']='https://example.invalid/table.pdf'
        if mode=='period':registry['sources'][0]['reportingYears']=[2022,2024,2025]
        path=tmp_path/'registry.json';path.write_text(json.dumps(registry))
        with pytest.raises(ValueError):load(path)


def test_state_restart_and_bounded_history(tmp_path):
    state=State(tmp_path);state.put('schedulingEnabled',True)
    with state.run() as run:state.checkpoint(run,'validate',count=36)
    restarted=State(tmp_path)
    assert restarted.get('schedulingEnabled') and restarted.history()[0]['outcome']=='completed'
    assert restarted.history()[0]['id']==run


def test_concurrent_lock(tmp_path):
    state=State(tmp_path)
    with state.run():
        with pytest.raises(Busy):
            with State(tmp_path).run():pass


def test_crash_releases_os_lock_and_recovers_stale_run(tmp_path):
    code='from phase6.state import State;import os; s=State(__import__("sys").argv[1]); c=s.run();c.__enter__();os._exit(7)'
    process=subprocess.run([sys.executable,'-B','-c',code,str(tmp_path)],capture_output=True)
    assert process.returncode==7
    state=State(tmp_path)
    with state.run():pass
    assert {r['outcome'] for r in state.history()}=={'completed','interrupted'}


@pytest.mark.parametrize('flag',['emergencyStop','cancel'])
def test_stop_blocks_new_run(tmp_path,flag):
    state=State(tmp_path);state.put(flag,True)
    with pytest.raises(Cancelled):
        with state.run():pass


def test_failure_and_cancellation_are_recorded(tmp_path):
    state=State(tmp_path)
    with pytest.raises(Cancelled):
        with state.run() as run:
            state.put('emergencyStop',True);state.checkpoint(run,'publish')
    assert state.history()[0]['outcome']=='cancelled'


def test_backoff_is_bounded_and_jittered():
    assert backoff(1,0)==pytest.approx(96) and backoff(1,1)==pytest.approx(144)
    assert backoff(100,1)<=103680


def test_scheduler_missed_run_catchup_and_no_duplicate(tmp_path,monkeypatch):
    state=State(tmp_path);engine=Engine(state,clock=lambda:1000)
    assert engine.tick()['outcome']=='automation-disabled'
    state.put('schedulingEnabled',True);state.put('nextCheck',900)
    calls=[]
    def run(mode,**kwargs):calls.append(mode);state.put('nextCheck',2000);return {'outcome':'unchanged'}
    monkeypatch.setattr(engine,'run',run)
    assert engine.tick()['outcome']=='unchanged'
    assert engine.tick()['outcome']=='not-due' and calls==['dry-run']
    state.put('retryAt',999);assert engine.due()


def test_worker_stop_and_one_shot(tmp_path,monkeypatch):
    state=State(tmp_path);engine=Engine(state)
    monkeypatch.setattr(engine,'tick',lambda:{'outcome':'automation-disabled'})
    worker(engine,once=True)
    assert state.get('workerPid') is None and status(tmp_path)['workerStatus']=='stopped'
    state.put('emergencyStop',True);worker(engine,once=True)


def test_public_status_sanitized(tmp_path):
    state=State(tmp_path);state.put('schedulingEnabled',True)
    state.put('password','must-not-be-public');state.put('lastFailure','source-unavailable')
    state.save('sources','fixture',{'id':'fixture','status':'source-unavailable','path':'private-path','token':'secret'})
    public=json.dumps(status(tmp_path))
    assert 'must-not-be-public' not in public and 'private-path' not in public and 'secret' not in public
    assert status(tmp_path)['lastFailureClassification']=='source-unavailable'


class Response:
    def __init__(self,code=200,body=b'%PDF-fixture'):
        self.status_code=code;self.body=body;self.headers={'Content-Type':'application/pdf','ETag':'"fixture-etag"'}
    def raise_for_status(self):
        if self.status_code>=400:raise requests.HTTPError()
    def iter_content(self,size):yield self.body
    def close(self):pass


def test_conditional_304_requires_verified_immutable_cache(tmp_path):
    class Session:
        calls=[]
        def get(self,*args,**kwargs):
            self.calls.append(kwargs)
            return Response(304 if len(self.calls)>1 else 200)
    session=Session();source={'id':'total','url':'https://www.ncrb.mha.gov.in/example.pdf','format':'pdf'}
    first=acquire(source,session=session,store=tmp_path)
    second=acquire(source,session=session,store=tmp_path,conditional=first)
    assert second['unchangedHTTP'] and second['sha256']==first['sha256']
    assert session.calls[-1]['headers']['If-None-Match']=='"fixture-etag"'
    (tmp_path/(first['sha256']+'.pdf')).write_bytes(b'changed')
    with pytest.raises(ValueError):acquire(source,session=session,store=tmp_path,conditional=first)


def test_periodic_body_hash_verification_does_not_trust_etag_indefinitely(tmp_path):
    class Session:
        calls=[]
        def get(self,*args,**kwargs):
            self.calls.append(kwargs)
            return Response(304 if kwargs.get('headers') else 200)
    clock=[1000000]
    session=Session();state=State(tmp_path);engine=Engine(state,session=session,clock=lambda:clock[0])
    source={'id':'total','url':'https://www.ncrb.mha.gov.in/example.pdf','format':'pdf'}
    with state.run() as run:
        first=engine.checked_source(source,run)
        clock[0]+=1
        second=engine.checked_source(source,run)
        clock[0]+=engine.registry['revisionSeconds']
        third=engine.checked_source(source,run)
    assert first['sha256']==second['sha256']==third['sha256']
    assert session.calls[1]['headers']['If-None-Match']=='"fixture-etag"'
    assert not session.calls[2].get('headers')
    assert state.rows('sources')[0]['lastFullContentCheck']==clock[0]


@pytest.mark.parametrize('kind',['outage','invalid','unknown-layout'])
def test_source_failures_quarantine_or_retry(tmp_path,kind):
    class Session:
        def get(self,*args,**kwargs):
            if kind=='outage':raise requests.ConnectionError()
            return Response(200,b'<html>unrecognized page</html>')
    state=State(tmp_path);engine=Engine(state,session=Session())
    with pytest.raises(Exception):engine.run('discover')
    assert state.history()[0]['outcome']=='failed'
    assert state.get('lastFailure') in ('invalid-artifact-or-layout','source-unavailable')
    assert state.get('retryAt')>time.time()
    if kind!='outage':assert state.rows('candidates')[0]['status']=='quarantined'


@pytest.mark.parametrize('query,count',[(CRIME_PAGE,2307),(POPULATION_PAGE,777)])
def test_keyset_pagination_beyond_old_limits(query,count):
    class Reader:
        valid_observation=staticmethod(lambda row:row)
        def run(self,q,**params):
            if q in (CRIME_COUNT,POPULATION_COUNT):return [{'count':count}]
            rows=[{'id':f'id-{i:06}','revisionId':'immutable-revision','value':i} for i in range(count)]
            return [{'observation':r} for r in rows if r['id']>params['after']][:params['limit']]
    rows=list(pages(Reader(),query,revisionId='immutable-revision'))
    assert len(rows)==count and len({r['id'] for r in rows})==count
    assert sum(r['value'] for r in rows)==sum(range(count))


def test_pagination_fails_closed_on_missing_or_cross_revision():
    class Reader:
        valid_observation=staticmethod(lambda row:row)
        def run(self,q,**params):return [{'count':2}] if q==CRIME_COUNT else [{'observation':{'id':'a','revisionId':'r'}}]
    with pytest.raises(RuntimeError):list(pages(Reader(),CRIME_PAGE,revisionId='r'))
    with pytest.raises(RuntimeError):list(pages(Reader(),CRIME_PAGE,revisionId='wrong'))


def test_registry_does_not_derive_year_from_clock(tmp_path,monkeypatch):
    state=State(tmp_path)
    class Session:
        def get(self,*args,**kwargs):return Response(200,b'<select name="year"><option value="2024">2024</option></select>')
    engine=Engine(state,session=Session(),clock=lambda:9999999999)
    result=engine.run('discover')
    assert result['listedYears']==[2024] and result['outcome']=='unchanged'


@pytest.mark.parametrize('count',[21,277,311])
def test_metadata_pages_do_not_truncate_sources_categories_or_revisions(count):
    from phase6.pagination import collection,SOURCE_PAGE
    class Reader:
        def run(self,q,**params):
            return [{'item':{'id':f'item-{i:05}'}} for i in range(count) if f'item-{i:05}'>params['after']][:params['limit']]
    rows=collection(Reader(),SOURCE_PAGE,revisionId='fixed-revision')
    assert len(rows)==count and len({r['id'] for r in rows})==count
