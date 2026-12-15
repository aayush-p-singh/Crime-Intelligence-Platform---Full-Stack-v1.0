"""Controlled synthetic CSV release adapter. Never registered in the live engine."""
import copy
import csv
import hashlib
import io
from pathlib import Path
from phase4.plan import node,identity
from phase5.acquisition import acquire
from phase5.extraction import csv_rows,number


def fixture(base, home, *, correction=0):
    categories={n['properties']['id']:n['properties'].get('family') for n in base['nodes'] if n['label']=='CrimeCategory'}
    templates={}
    for n in base['nodes']:
        p=n['properties']
        if n['label'].endswith('Observation') and p.get('revisionId')==base['modernRevisionId'] and p['referenceYear']==2024:
            family=categories.get(p.get('categoryId'))
            if p['metricType']=='registered_cases' and family in ('total','women','cyber'):
                templates[p['jurisdictionId'],family]=n
            if n['label']=='PopulationObservation':templates[p['jurisdictionId'],'population']=n
    jurisdictions=sorted({key[0] for key in templates})
    stream=io.StringIO();writer=csv.writer(stream);writer.writerow(['year','jurisdiction','total','women','cyber','population'])
    for year in range(2025,2045):
        national=[0,0,0,0]
        for index,jid in enumerate(jurisdictions):
            values=[templates[jid,f]['properties']['value']+(year-2024) for f in ('total','women','cyber')]
            if index==0:values[0]+=correction
            values.append(templates[jid,'population']['properties']['value']+(year-2024)*100000)
            national=[a+b for a,b in zip(national,values)]
            writer.writerow([year,jid,*values])
        writer.writerow([year,'NATIONAL',*national])
    data=stream.getvalue().encode()
    class Session:
        def get(self,*args,**kwargs):
            class Response:
                status_code=200
                headers={'Content-Type':'text/csv'}
                def iter_content(self,size):yield data
                def raise_for_status(self):pass
                def close(self):pass
            return Response()
    home=Path(home);store=home/'sources';store.mkdir(parents=True,exist_ok=True)
    source=acquire({'id':'synthetic-fixture','url':'https://www.ncrb.mha.gov.in/fixture-only.csv','format':'csv'},session=Session(),store=store)
    path=store/(source['sha256']+'.csv')
    rows=csv_rows(path.read_bytes())
    updates=[];totals={};observed={}
    for lineno,row in enumerate(rows[1:],2):
        year=int(row[0]);jid=row[1];values=[number(c,count=True) for c in row[2:]]
        if jid=='NATIONAL':
            assert observed[year]==36 and totals[year]==values
            continue
        observed[year]=observed.get(year,0)+1
        totals[year]=[a+b for a,b in zip(totals.get(year,[0,0,0,0]),values)]
        for family,value in zip(('total','women','cyber','population'),values):
            n=copy.deepcopy(templates[jid,family]);p=n['properties']
            p.update(referenceYear=year,value=value,sourceAuthority='synthetic-test-only',observationMethod='synthetic-test-only',
                sourceArtifacts=['sha256:'+source['sha256']],sourceLocator=f'Synthetic CSV row {lineno}, {family}',
                qualityFlags=['SYNTHETIC_TEST_ONLY','NOT_ACTUAL_OFFICIAL_DATA'])
            if family=='population':p.update(originalValue=value/100000,originalUnit='lakh')
            p['logicalKey']=identity('metric',jid,year,p['metricType'],p.get('categoryId','population'))
            updates.append(n)
    release=node('SourceRelease',identity('source',source['sha256']),artifact='sha256:'+source['sha256'],contentSha256=source['sha256'],
        sourceAuthority='synthetic-test-only',provenanceStatus='controlled-isolated-fixture-not-official',publicationDateStatus='not-applicable',
        retrievalDateStatus='verified',retrievedAt=source['retrievedAt'],title='Synthetic release: not actual official statistics')
    return updates,[release],[{'path':str(path),'sha256':source['sha256']}],totals[2044]
