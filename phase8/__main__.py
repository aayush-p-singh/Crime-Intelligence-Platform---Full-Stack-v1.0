"""Explicit owner-local research and lifecycle controls; no automatic retraining."""
import argparse
import json
import sys
import time
from pathlib import Path

from recovery.assets import ROOT, write_json
sys.path.insert(0,str(ROOT/'crime-intelligence-platform'))
from application_config import ApplicationConfig
from graph.neo4j_connection import Neo4jConnection
from phase8.dataset import LOCAL, extract, build, feasibility, save, feature_rows
from phase8.evaluation import evaluate, POLICY
from phase8.registry import Registry, atomic
from phase8.service import ForecastService


def run():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('command',choices=['inspect','dataset','baselines','candidates','backtest','registry','forecast','approve','reject','retire','verify','rollback'])
    p.add_argument('--home',type=Path,default=LOCAL);p.add_argument('--config',type=Path,default=ROOT/'.recovery-local/primary.local.json')
    p.add_argument('--cutoff',type=int);p.add_argument('--model');p.add_argument('--target',default='total');p.add_argument('--scope',default='national');p.add_argument('--year',type=int)
    args=p.parse_args();registry=Registry(args.home)
    if args.command=='registry':return registry.entries()
    if args.command=='verify':
        return {'verifiedModelIds':[registry.load(i)['modelId'] for i in registry.entries()['models']]}
    if args.command=='rollback' and not args.model:return registry.clear_selection()
    database=Neo4jConnection(ApplicationConfig(reader_mode='temporal',recovery_config_path=str(args.config)))
    try:
        if args.command=='forecast':return ForecastService(database,registry).result(args.target,args.scope,args.year)
        t=time.perf_counter();snapshot=extract(database);seconds=time.perf_counter()-t
        if args.command in ('approve','reject','retire','rollback'):
            revs={'crime_revision':snapshot['crimeRevisionId'],'demographic_revision':snapshot['demographicRevisionId']}
            return registry.rollback(args.model,**revs) if args.command=='rollback' else registry.transition(args.model,{'approve':'approved','reject':'rejected','retire':'retired'}[args.command],**revs)
        matrix=feasibility(snapshot)
        if args.command=='inspect':return {'matrix':matrix,'extractionSeconds':seconds}
        dataset=build(snapshot,args.cutoff);save(dataset,args.home)
        atomic(args.home/'raw-snapshots'/(dataset['datasetSha256']+'.json'),snapshot)
        atomic(args.home/'features'/(dataset['datasetSha256']+'.json'),feature_rows(dataset))
        manifest={k:v for k,v in dataset.items() if k!='payload'} | {k:v for k,v in dataset['payload'].items() if k not in ('rows','sources','categories','jurisdictions')}
        manifest.update(rowCount=len(dataset['payload']['rows']),jurisdictions=36,sourceReleaseIds=[s['id'] for s in dataset['payload']['sources']],
                        includedCategoryIds=sorted({r['categoryId'] for r in dataset['payload']['rows']}),
                        includedYears=sorted({r['referenceYear'] for r in dataset['payload']['rows']}))
        write_json(ROOT/'phase8/evidence/dataset-manifest.json',manifest)
        write_json(ROOT/'phase8/evidence/feasibility.json',{'matrix':matrix,'extractionSeconds':seconds,'policy':POLICY})
        if args.command=='dataset':return manifest
        experiment=evaluate(dataset)
        atomic(args.home/'folds.json',[{'categoryId':r['categoryId'],'method':r['method'],
                                      'folds':[{'targetYear':f['targetYear'],'trainingYears':f['trainingYears']} for f in r['folds']]}
                                     for r in experiment['results'] if 'folds' in r])
        if args.command=='baselines':experiment['artifacts']=[a for a in experiment['artifacts'] if a['model']['method']!='pooled_ridge']
        if args.command=='candidates':experiment['artifacts']=[a for a in experiment['artifacts'] if a['model']['method']=='pooled_ridge']
        atomic(args.home/'fold-predictions.json',experiment['predictions'])
        ids=[registry.register(dataset,item) for item in experiment['artifacts']]
        evidence={k:v for k,v in experiment.items() if k not in ('artifacts','predictions')}
        evidence.update(modelIds=ids,extractionSeconds=seconds,modelArtifacts=len(ids),
                        artifactBytes=sum(registry.path(i).stat().st_size for i in ids),approvedModels=0,
                        trainingDurationsSeconds=[{'categoryId':a['categoryId'],'method':a['model']['method'],'seconds':a['trainingSeconds']} for a in experiment['artifacts']])
        # Full per-jurisdiction errors/values remain in owner-local research results.
        atomic(args.home/'experiment.json',evidence)
        for r in evidence['results']:
            r.pop('jurisdictionMetrics',None);r.pop('largestAbsoluteErrors',None)
        write_json(ROOT/'phase8/evidence/experiments.json',evidence)
        return {'modelsEvaluated':len(ids),'approvedModels':0,'datasetSha256':dataset['datasetSha256'],'evaluationSeconds':experiment['evaluationSeconds']}
    finally:database.close()


if __name__=='__main__':
    try:print(json.dumps(run(),indent=2,allow_nan=False))
    except (ValueError,OSError) as error:raise SystemExit('Forecast research refused: '+str(error)) from None
