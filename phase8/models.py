"""Small prespecified candidate set; JSON parameters, never pickle/joblib artifacts."""
import math
import numpy as np
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler

METHODS = ('persistence', 'historical_mean', 'drift', 'pooled_ridge')


def series(rows):
    result = {}
    for r in rows:
        result.setdefault(r['jurisdictionId'], []).append(r)
    for values in result.values():
        values.sort(key=lambda r: r['referenceYear'])
        years = [v['referenceYear'] for v in values]
        if len(set(years)) != len(years) or any(b != a+1 for a,b in zip(years, years[1:])):
            raise ValueError('Duplicate or non-contiguous annual sequence')
        if len({r['boundaryId'] for r in values}) != 1 or len({r['categoryId'] for r in values}) != 1:
            raise ValueError('Incompatible statistical sequence')
        if any(r['value'] is None for r in values):
            raise ValueError('Missing count; never zero-filled')
    if not result:
        raise ValueError('No observations')
    if len({tuple(r['referenceYear'] for r in values) for values in result.values()}) != 1:
        raise ValueError('Incomplete jurisdiction-year coverage')
    return result


def fit(rows, method):
    if method not in METHODS:
        raise ValueError('Unsupported forecasting method')
    grouped = series(rows)
    minimum = 2 if method in ('drift', 'pooled_ridge') else 1
    if min(map(len, grouped.values())) < minimum:
        raise ValueError('Insufficient training periods for method')
    cutoff = max(r['referenceYear'] for r in rows)
    result = {'method':method, 'trainingCutoff':cutoff, 'series':{j: [r['value'] for r in values] for j,values in grouped.items()},
              'parameters':{}, 'features':{
                  'persistence':['last compatible annual count'],
                  'historical_mean':['training-only compatible annual counts'],
                  'drift':['first and last compatible annual counts','elapsed training years'],
                  'pooled_ridge':['log1p(lag1 count)'],
              }[method], 'hyperparameters':{}, 'randomSeed':None}
    if method == 'pooled_ridge':
        x,y=[],[]
        for values in grouped.values():
            for a,b in zip(values, values[1:]):
                x.append([math.log1p(a['value'])]);y.append(math.log1p(b['value']))
        scaler = StandardScaler().fit(x)
        model = Ridge(alpha=10.0, solver='svd').fit(scaler.transform(x),y)
        result.update(parameters={'mean':float(scaler.mean_[0]), 'scale':float(scaler.scale_[0]),
                                  'coefficient':float(model.coef_[0]),'intercept':float(model.intercept_)},
                      hyperparameters={'alpha':10.0,'solver':'svd','tuned':False},
                      features=['fold-local standardized log1p(lag1 count)'], trainingPairs=len(x))
    return result


def predict(model, year):
    if type(year) is not int or year != model['trainingCutoff']+1:
        raise ValueError('Only the next reporting period is supported')
    result = {}
    for j,values in model['series'].items():
        method = model['method']
        if method == 'persistence':
            v = values[-1]
        elif method == 'historical_mean':
            v = sum(values)/len(values)
        elif method == 'drift':
            v = values[-1]+(values[-1]-values[0])/(len(values)-1)
        elif method == 'pooled_ridge':
            p = model['parameters']
            log = p['intercept'] + p['coefficient']*(math.log1p(values[-1])-p['mean'])/p['scale']
            v = math.expm1(min(log, 40))
        else:
            raise ValueError('Unsupported model artifact method')
        if not math.isfinite(v):
            raise ValueError('Non-finite forecast')
        result[j] = max(0.,float(v))
    return result
