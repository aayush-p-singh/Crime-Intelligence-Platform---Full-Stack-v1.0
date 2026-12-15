"""A new role has no database identity until its first successful owned startup."""
import json
from pathlib import Path
from phase5.plan import build_plan
from phase6.state import State
from phase6.operations import candidate,rehearse


def test_fresh_rehearsal_starts_before_strict_database_identity_validation(tmp_path,monkeypatch):
    import phase6.operations as operations
    import phase6.graph as graph
    import recovery.graph as recovery_graph
    import recovery.local_neo4j as lifecycle
    monkeypatch.setattr(operations,'ROOT',tmp_path)
    home=tmp_path/'owned-rehearsal';home.mkdir()
    path=tmp_path/'.recovery-local/cade-rehearsal.local.json';path.parent.mkdir()
    config={'role':'cade-rehearsal','home':str(home),'database_id':None}
    events=[]
    def prepare(role):events.append('prepare');path.write_text('{}')
    def start(role):events.append('start');config['database_id']='enrolled-after-start'
    def target(p):
        assert config['database_id']=='enrolled-after-start'
        events.append('strict-identity-check');return config
    class Session:
        def __enter__(self):return self
        def __exit__(self,*a):pass
        def run(self,query):
            class Result:
                def single(self):return {'n':0 if 'GraphSchema' in query else 36}
            return Result()
    class Driver(Session):
        def session(self,**kwargs):return Session()
    monkeypatch.setattr(lifecycle,'prepare',prepare)
    monkeypatch.setattr(lifecycle,'config_for_role',lambda role:(path,config,home))
    monkeypatch.setattr(operations,'start',start)
    monkeypatch.setattr(operations,'stop',lambda role:events.append('stop'))
    monkeypatch.setattr(operations,'target',target)
    monkeypatch.setattr(recovery_graph,'connect',lambda cfg:Driver())
    monkeypatch.setattr(graph,'bootstrap',lambda *a,**k:events.append('bootstrap'))
    monkeypatch.setattr(operations,'align_rehearsal',lambda *a,**k:events.append('align'))
    monkeypatch.setattr(operations,'transact',lambda *a,**k:{'rolledBack':True,'passed':True})
    state=State(tmp_path/'journal');base=build_plan()
    row=candidate(state,base,base,{'reviewReasons':['test-only-enrollment-order']})
    assert rehearse(state,row['hash'],path,base)['rolledBack']
    assert events==['prepare','start','strict-identity-check','bootstrap','align','stop']
