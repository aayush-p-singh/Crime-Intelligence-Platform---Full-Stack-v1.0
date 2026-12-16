"""Expanding annual origin evaluation; temporal samples are years, not 36 IID rows."""
import math
import time
import numpy as np
from phase8.models import METHODS, fit, predict, series
from phase8.dataset import verify

POLICY = {'version':'conservative-local-release-v1', 'minimumComparablePeriods':8,
          'minimumOrigins':5, 'minimumJurisdictions':36, 'minimumBaselineImprovement':0.0,
          'automaticPromotion':False, 'automaticRetraining':False,
          'rationale':'Prespecified conservative release floor, not a statistical sufficiency theorem; five years alone cannot validate stable errors, structural change or interval coverage.'}


def metrics(actual, predicted, scales=None):
    a,p = np.array(actual,dtype=float),np.array(predicted,dtype=float)
    if len(a) == 0 or a.shape != p.shape or not np.isfinite(a).all() or not np.isfinite(p).all() or (a<0).any() or (p<0).any():
        raise ValueError('Invalid evaluation values')
    errors = p-a
    out = dict(n=len(a), mae=float(np.abs(errors).mean()), rmse=float(np.sqrt(np.mean(errors**2))),
               wape=float(np.abs(errors).sum()/a.sum()) if a.sum()>0 else None,
               signedBias=float(errors.mean()), mase=None, maseDefined=0)
    if scales is not None:
        if len(scales)!=len(a):raise ValueError('Scaling denominator coverage mismatch')
        ratios=[abs(e)/s for e,s in zip(errors,scales) if s is not None and s>0]
        out.update(mase=float(np.mean(ratios)) if ratios else None, maseDefined=len(ratios))
    return out


def folds(rows):
    series(rows)
    years=sorted({r['referenceYear'] for r in rows})
    return [(y,[r for r in rows if r['referenceYear']<y],[r for r in rows if r['referenceYear']==y]) for y in years[1:]]


def eligibility(category, rows, results, method, latest_year):
    years=sorted({r['referenceYear'] for r in rows})
    origins=len(results.get('folds',[]))
    reasons=[]
    if len(years)<POLICY['minimumComparablePeriods']:reasons.append('insufficient-comparable-periods')
    if origins<POLICY['minimumOrigins']:reasons.append('insufficient-temporal-origins')
    if len({r['jurisdictionId'] for r in rows})!=36:reasons.append('incomplete-jurisdictions')
    if any(r['value'] is None for r in rows):reasons.append('missing-observations')
    if not years or max(years)!=latest_year:reasons.append('not-latest-accepted-period')
    if category.get('comparabilityStatus')!='comparable-with-qualification':reasons.append('definition-not-qualified-for-release')
    if 2024 in years and len(years)<8:reasons.append('unvalidated-post-transition-regime')
    if not results.get('aggregate'):reasons.append('no-valid-backtest')
    if method!='persistence' and (results.get('baselineRelativeWapeImprovement') is None or results['baselineRelativeWapeImprovement']<=0):reasons.append('no-established-baseline-gain')
    if not results.get('stabilityVerified',False):reasons.append('error-stability-not-established')
    if not results.get('uncertaintyValidated',False):reasons.append('uncertainty-not-calibrated')
    return {'eligible':not reasons,'reasons':reasons,'policy':POLICY['version']}


def evaluate(dataset):
    verify(dataset);start=time.perf_counter();payload=dataset['payload'];rows=payload['rows'];outputs=[];research_predictions=[];artifacts=[]
    for category in payload['categories']:
        selected=[r for r in rows if r['categoryId']==category['id']]
        if not selected:continue
        try:
            temporal=folds(selected)
            series(selected)
        except ValueError as error:
            outputs.append({'categoryId':category['id'],'status':'excluded','reason':str(error)})
            continue
        for method in METHODS:
            records=[];per_fold=[];fit_seconds=0.
            for year,train,test in temporal:
                t=time.perf_counter()
                try:model=fit(train,method)
                except ValueError:continue
                fit_seconds+=time.perf_counter()-t
                pred=predict(model,year);base=predict(fit(train,'persistence'),year)
                grouped=series(train)
                fold=[]
                for r in test:
                    values=[v['value'] for v in grouped[r['jurisdictionId']]]
                    scale=float(np.mean(np.abs(np.diff(values)))) if len(values)>1 else None
                    item=dict(jurisdictionId=r['jurisdictionId'],year=year,actual=r['value'],predicted=pred[r['jurisdictionId']],baseline=base[r['jurisdictionId']],scale=scale)
                    records.append(item);fold.append(item)
                fm=metrics([r['actual'] for r in fold],[r['predicted'] for r in fold],[r['scale'] for r in fold])
                per_fold.append({'targetYear':year,'trainingYears':sorted({r['referenceYear'] for r in train}),
                                 'trainingCells':len(train),'metrics':fm,
                                 'national':{'actual':sum(r['actual'] for r in fold),'predicted':sum(r['predicted'] for r in fold)},
                                 'trainedFeatureParameters':model['parameters']})
            summary={'categoryId':category['id'],'method':method,'folds':per_fold,'fitSeconds':fit_seconds,
                     'temporalOrigins':len(per_fold),'evaluationCells':len(records),'aggregate':None,
                     'baselineRelativeWapeImprovement':None,'stabilityVerified':False,'uncertaintyValidated':False}
            if records:
                actual=[r['actual'] for r in records];pred=[r['predicted'] for r in records]
                summary['aggregate']=metrics(actual,pred,[r['scale'] for r in records])
                baseline=metrics(actual,[r['baseline'] for r in records]);summary['sameFoldPersistence']=baseline
                b=baseline['wape'];v=summary['aggregate']['wape']
                summary['baselineRelativeWapeImprovement']=(b-v)/b if b is not None and b>0 else None
                macro=[]
                for jid in sorted({r['jurisdictionId'] for r in records}):
                    own=[r for r in records if r['jurisdictionId']==jid]
                    macro.append({'jurisdictionId':jid,**metrics([r['actual'] for r in own],[r['predicted'] for r in own],[r['scale'] for r in own])})
                summary['jurisdictionMetrics']=macro
                defined=[m['wape'] for m in macro if m['wape'] is not None]
                summary['macroWape']=sum(defined)/len(defined) if defined else None
                summary['macroWapeDefined']=len(defined)
                summary['nationalMetrics']=metrics([f['national']['actual'] for f in per_fold],[f['national']['predicted'] for f in per_fold])
                summary['largestAbsoluteErrors']=[{k:r[k] for k in ('jurisdictionId','year','actual','predicted')} for r in sorted(records,key=lambda r:abs(r['predicted']-r['actual']),reverse=True)[:3]]
            summary['eligibility']=eligibility(category,selected,summary,method,payload['trainingCutoff'])
            outputs.append(summary)
            research_predictions.extend({'categoryId':category['id'],'method':method,**r} for r in records)
            try:
                t=time.perf_counter();model=fit(selected,method);fit_duration=time.perf_counter()-t
                artifacts.append({'categoryId':category['id'],'model':model,'evaluation':summary,'trainingSeconds':fit_duration})
            except ValueError:pass
    return {'datasetSha256':dataset['datasetSha256'],'policy':POLICY,'results':outputs,
            'evaluationSeconds':time.perf_counter()-start,'evaluationKind':'retrospective expanding-year; not point-in-time',
            'uncertainty':{'available':False,'reason':'At most two shared annual origins per exact definition; correlated jurisdictions cannot substitute for calibration years. No nominal intervals or confidence scores.'},
            'artifacts':artifacts,'predictions':research_predictions}
