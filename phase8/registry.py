"""Local immutable JSON artifacts, verified datasets, explicit approval and rollback."""
import importlib.metadata
import json
import os
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path

from recovery.assets import content_hash
from phase8.dataset import LOCAL, save, verify
from phase8.models import METHODS


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def atomic(path, value):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    temp=path.with_name(path.name+'.'+uuid.uuid4().hex+'.tmp')
    try:
        with temp.open('x',encoding='utf-8') as f:
            json.dump(value,f,sort_keys=True,indent=2,allow_nan=False);f.write('\n');f.flush();os.fsync(f.fileno())
        os.replace(temp,path)
    finally:
        if temp.exists():temp.unlink()


class Registry:
    def __init__(self,home=LOCAL):
        self.home=Path(home)

    def entries(self):
        path=self.home/'registry.json'
        if not path.exists():return {'models':{},'active':{}}
        if path.stat().st_size>1024*1024:raise ValueError('Registry index resource budget exceeded')
        return read(path)

    def path(self,identifier):
        if not isinstance(identifier,str) or not re.fullmatch(r'[a-f0-9]{64}',identifier):
            raise ValueError('Invalid model identity')
        return self.home/'models'/(identifier+'.json')

    def register(self,dataset,item):
        save(dataset,self.home)
        manifest={'formatVersion':1,'modelVersion':'phase8-v1','datasetSha256':dataset['datasetSha256'],
                  'datasetTransformationVersion':dataset['payload']['transformationVersion'],
                  'crimeRevisionId':dataset['payload']['crimeRevisionId'],
                  'demographicRevisionId':dataset['payload']['demographicRevisionId'],
                  'demographicFeaturesUsed':False,'categoryId':item['categoryId'],
                  'model':item['model'],'evaluation':{k:v for k,v in item['evaluation'].items() if k!='fitSeconds'},
                  'dependencies':{p:importlib.metadata.version(p) for p in ('numpy','scikit-learn')},
                  'limitations':['Registered cases are not all actual incidence.','Retrospective corrected vintage; not genuine point-in-time.',
                                 'Annual origins and jurisdictions are dependent; no validated uncertainty.']}
        identifier=content_hash(manifest);path=self.path(identifier)
        if path.exists():self.load(identifier)
        else:atomic(path,{'modelId':identifier,'artifactSha256':content_hash(item['model']),'manifest':manifest,
                         'trainedAt':datetime.now(timezone.utc).isoformat()})
        index=self.entries()
        index['models'].setdefault(identifier,{'status':'evaluated','categoryId':item['categoryId']})
        atomic(self.home/'registry.json',index)
        return identifier

    def load(self,identifier):
        artifact=read(self.path(identifier));manifest=artifact['manifest']
        if artifact['modelId']!=identifier or content_hash(manifest)!=identifier or content_hash(manifest['model'])!=artifact['artifactSha256']:
            raise ValueError('Model checksum mismatch')
        model=manifest['model']
        if model['method'] not in METHODS or manifest['formatVersion']!=1:
            raise ValueError('Unsupported model format')
        dataset=verify(read(self.home/'datasets'/(manifest['datasetSha256']+'.json')))
        if dataset['datasetSha256']!=manifest['datasetSha256']:
            raise ValueError('Model/dataset identity mismatch')
        return artifact

    @staticmethod
    def stale(artifact,crime_revision,demographic_revision=None):
        from phase8.dataset import VERSION
        m=artifact['manifest']
        return m['crimeRevisionId']!=crime_revision or m.get('datasetTransformationVersion')!=VERSION or m['modelVersion']!='phase8-v1' or (m['demographicFeaturesUsed'] and m['demographicRevisionId']!=demographic_revision)

    def releasable(self,artifact):
        from phase8.evaluation import eligibility
        m=artifact['manifest'];dataset=verify(read(self.home/'datasets'/(m['datasetSha256']+'.json')))
        category=next(c for c in dataset['payload']['categories'] if c['id']==m['categoryId'])
        rows=[r for r in dataset['payload']['rows'] if r['categoryId']==m['categoryId']]
        check=eligibility(category,rows,m['evaluation'],m['model']['method'],dataset['payload']['trainingCutoff'])
        return check['eligible'] and m['evaluation']['eligibility']==check

    def transition(self,identifier,status,*,crime_revision,demographic_revision=None):
        if status not in ('approved','rejected','retired'):
            raise ValueError('Unsupported registry transition')
        artifact=self.load(identifier);index=self.entries()
        if identifier not in index['models']:raise ValueError('Unregistered model')
        category=artifact['manifest']['categoryId']
        if status=='approved':
            if not self.releasable(artifact):
                raise ValueError('Model fails forecasting eligibility; approval refused')
            if self.stale(artifact,crime_revision,demographic_revision):raise ValueError('Model requires reevaluation for current revisions')
            if index['models'][identifier]['status'] in ('rejected','retired'):raise ValueError('Retired/rejected model requires new evaluation')
            index['active'][category]=identifier
        elif index['active'].get(category)==identifier:
            del index['active'][category]
        index['models'][identifier]['status']=status
        atomic(self.home/'registry.json',index)
        return {'modelId':identifier,'status':status}

    def rollback(self,identifier,**revisions):
        index=self.entries()
        if index['models'].get(identifier,{}).get('status')!='approved':
            raise ValueError('Rollback requires a previously approved eligible model')
        return self.transition(identifier,'approved',**revisions)

    def clear_selection(self):
        index=self.entries();index['active']={};atomic(self.home/'registry.json',index)
        return {'active':{},'artifactsPreserved':True}
