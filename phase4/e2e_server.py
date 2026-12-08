"""Explicit test-only server: real isolated temporal-test graph, mocked trusted signing boundary."""
import argparse
import json
import sys
import time
from recovery.assets import ROOT
sys.path.insert(0,str(ROOT/'crime-intelligence-platform'))
from app import create_app
from application_config import ApplicationConfig
from phase3.tests.support import ISSUER,TEST_USER,verifier,token


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--reader',choices=['legacy','temporal'],default='temporal');args=parser.parse_args()
    config=ApplicationConfig(environment='test',reader_mode=args.reader,recovery_config_path=str(ROOT/'.recovery-local/temporal-test.local.json'),auth_url=ISSUER,auth_public_key='test-public-key',request_limit=100)
    app=create_app(config,auth_verifier=verifier(config))
    session={'access_token':token(),'token_type':'bearer','expires_in':3600,'expires_at':time.time()+3600,'refresh_token':'test-only-no-live-refresh','user':{'id':TEST_USER,'email':'phase4@example.invalid','aud':'authenticated','role':'authenticated','app_metadata':{'provider':'google'},'user_metadata':{'full_name':'Phase4 Test Operator'}}}
    directory=ROOT/'.recovery-local/phase4-evidence';directory.mkdir(exist_ok=True)
    (directory/'session.local.json').write_text(json.dumps(session),encoding='utf-8')
    app.run(host='127.0.0.1',port=5001,debug=False,use_reloader=False)


if __name__=='__main__':main()
