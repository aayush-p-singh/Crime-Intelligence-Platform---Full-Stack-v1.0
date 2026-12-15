"""Preserved flat regressions and isolated temporal regressions with external sockets blocked."""
import json
import logging
import os
import socket
import sys
from recovery.assets import ROOT,write_json


def main():
    for key in list(os.environ):
        if key.startswith(('NEO4J_','SARVAM_','GNANI_','VITE_','SUPABASE_','CIP_')):os.environ.pop(key)
    os.environ['PYTEST_DISABLE_PLUGIN_AUTOLOAD']='1'
    import dotenv
    dotenv.load_dotenv=lambda *args,**kwargs:False
    def guard(original):
        def allowed(sock,address):
            if not isinstance(address,tuple) or address[0] not in ('127.0.0.1','::1'):raise RuntimeError('External sockets are blocked in Phase 4 tests')
            return original(sock,address)
        return allowed
    socket.socket.connect=guard(socket.socket.connect);socket.socket.connect_ex=guard(socket.socket.connect_ex)
    logging.getLogger('neo4j').setLevel(logging.CRITICAL)
    sys.path.insert(0,str(ROOT/'crime-intelligence-platform'))
    import pytest
    class Capture:
        def __init__(self):self.results=[];self.collected=0
        def pytest_collection_finish(self,session):self.collected=len(session.items)
        def pytest_runtest_logreport(self,report):
            if report.when=='call' or report.when=='setup' and report.outcome!='passed':self.results.append({'test':report.nodeid,'outcome':report.outcome,'seconds':round(report.duration,4)})
    capture=Capture();logs=ROOT/'.recovery-local/phase5';logs.mkdir(exist_ok=True)
    result=pytest.main(['recovery/tests','crime-intelligence-platform/tests/executive_briefing','phase3/tests','phase4/tests','phase5/tests','-q','-p','no:cacheprovider',f'--junitxml={logs/"backend.xml"}'],plugins=[capture])
    write_json(ROOT/'phase5/evidence/backend-tests.json',{'collected':capture.collected,'exitCode':int(result),**{s:sum(r['outcome']==s for r in capture.results) for s in ('passed','failed','skipped')},'preservedLegacyTests':122,'externalNetworkBlocked':True,'dotenvDisabled':True,'results':capture.results})
    return int(result)


if __name__=='__main__':raise SystemExit(main())
