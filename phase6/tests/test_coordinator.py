"""Coordinator wiring uses controlled evidence; actual publication is covered in lifecycle tests."""
import json
from pathlib import Path
import pytest
from recovery.assets import ROOT
from phase6.engine import Engine
from phase6.state import State
from phase6.graph import accepted_plan
from phase6.tests.adapter import fixture
from phase5.extraction import csv_rows,number


class ControlledAdapter:
    def discover(self,engine,run):
        engine.state.event('controlled-discovery',run=run,syntheticOnly=True)
        return {'listedYears':[2044],'newerListedYears':[2044],'outcome':'new-release-available','syntheticOnly':True}

    def acquire(self,engine,run):
        engine.state.checkpoint(run,'acquire',syntheticOnly=True)
        base=accepted_plan(engine.config,engine.state.home)
        self.updates,self.sources,artifacts,_=fixture(base,engine.state.home)
        existing={n['properties']['id']:n for n in base['nodes']}
        self.sources=[existing.get(n['properties']['id'],n) for n in self.sources]
        self.artifact=artifacts[0]
        return [{'id':'controlled-fixture','sha256':self.artifact['sha256'],'format':'csv'}]

    def normalize(self,engine,entries):
        rows=csv_rows(Path(self.artifact['path']).read_bytes())
        bundle={};totals={};coverage={}
        for row in rows[1:]:
            year,jid=int(row[0]),row[1];values=[number(v,count=True) for v in row[2:]]
            if jid=='NATIONAL':
                assert totals[year]==values and coverage[year]==36
            else:
                coverage[year]=coverage.get(year,0)+1
                totals[year]=[a+b for a,b in zip(totals.get(year,[0,0,0,0]),values)]
                bundle.setdefault(str(year),{'rows':[]})['rows'].append({'jurisdictionId':jid,'values':values})
        return bundle

    def project(self,engine,base,bundle,entries):return self.updates,self.sources


def test_coordinator_controlled_discovery_to_candidate_and_publication_dispatch(tmp_path,monkeypatch):
    config=ROOT/'.recovery-local/cade-test.local.json'
    if not config.exists():pytest.fail('Dedicated test target required')
    # Keep this probe's local journal separate; no test adapter is exposed via production CLI.
    state=State(tmp_path)
    adapter=ControlledAdapter()
    with pytest.raises(ValueError,match='cade-test'):
        Engine(state,ROOT/'.recovery-local/primary.local.json',_test_adapter=adapter)
    engine=Engine(state,config,_test_adapter=adapter)
    # The accepted test target may already contain retained synthetic history; copy
    # its immutable selection plan into this probe's isolated journal.
    base=accepted_plan(config)
    from phase6.revisions import save_plan
    save_plan(state.home,base)
    result=engine.run('dry-run',force_revision=True)
    assert result['outcome']=='validated' and result['writes'] is False
    row=state.rows('candidates')[0]
    assert row['policy']['synthetic'] and row['baseHash']==base['planSha256']
    calls=[]
    def dispatch(digest,**kwargs):
        calls.append(digest)
        return {'outcome':'published','writes':False,'publicationTransportMocked':True}
    monkeypatch.setattr(engine,'apply',dispatch)
    result=engine.run('sync',force_revision=True)
    assert result['publicationTransportMocked'] and calls==[row['hash']]
    with state.db() as db:
        events={r[0] for r in db.execute('SELECT event FROM audit')}
    assert {'discover','acquire','verify','extract-normalize-validate-reconcile','compare-revisions','create-candidate'}.issubset(events)


def test_restart_after_commit_does_not_republish_when_journal_ack_is_stale(tmp_path,monkeypatch):
    import phase6.engine as module
    import sys
    this_module=sys.modules[ControlledAdapter.__module__]
    from phase6.registry import fingerprint
    from phase6.revisions import successor,save_plan
    from phase5.plan import build_plan
    config=ROOT/'.recovery-local/cade-test.local.json'
    state=State(tmp_path);adapter=ControlledAdapter();engine=Engine(state,config,_test_adapter=adapter)
    previous=build_plan()
    updates,sources,_,_=fixture(previous,tmp_path)
    existing={n['properties']['id']:n for n in previous['nodes']}
    sources=[existing.get(n['properties']['id'],n) for n in sources]
    already_committed,_=successor(previous,updates,sources,registry_hash=fingerprint(engine.registry),synthetic=True)
    save_plan(state.home,already_committed)
    from phase6.operations import candidate
    candidate(state,already_committed,previous,{'reviewReasons':[],'synthetic':True})
    # The graph-side commit is independently covered in the database lifecycle test;
    # this fault boundary simulates its successful commit with an old local journal.
    monkeypatch.setattr(module,'accepted_plan',lambda *a,**k:already_committed)
    monkeypatch.setattr(this_module,'accepted_plan',lambda *a,**k:already_committed)
    monkeypatch.setattr(module,'verify',lambda *a,**k:{'complete':True})
    def duplicate(*a,**k):raise AssertionError('Duplicate publication after commit')
    monkeypatch.setattr(engine,'apply',duplicate)
    result=engine.run('sync',force_revision=True)
    assert result['outcome']=='unchanged' and result['writes'] is False and result['acceptedSnapshotReconciled']
    assert len(state.rows('candidates'))==1
    assert state.rows('candidates')[0]['status']=='published'
    assert state.rows('candidates')[0]['publicationAcknowledgementRecovered']
