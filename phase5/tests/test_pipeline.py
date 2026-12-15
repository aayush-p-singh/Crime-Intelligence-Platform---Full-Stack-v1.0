import copy
import io
import json
import zipfile
from pathlib import Path

import pytest
import requests

from phase5.acquisition import acquire, signature, trusted
from phase5.extraction import alias, csv_rows, excel_rows, extract, number
from phase5.plan import build_plan
from phase4.plan import validate_plan
from recovery.assets import ROOT


@pytest.mark.parametrize('url', ['http://www.ncrb.gov.in/a', 'https://ncrb.gov.in.evil.example/a', 'https://user:secret@www.ncrb.gov.in/a', 'https://example.com/a', 'file:///tmp/data', 'https://www.ncrb.gov.in:444/a'])
def test_untrusted_sources(url):
    with pytest.raises(ValueError): trusted(url)


@pytest.mark.parametrize('data,kind', [(b'<html>Denied</html>', 'pdf'), (b'PK', 'xlsx'), (b'', 'csv'), (b'<html>oops', 'csv')])
def test_invalid_downloads(data, kind):
    with pytest.raises(ValueError): signature(data, kind)


class Response:
    status_code = 200
    headers = {'Content-Type': 'application/pdf'}
    def iter_content(self, size): yield b'%PDF-1.4\nfixture'
    def close(self): pass
    def raise_for_status(self): pass


class Session:
    def get(self, *args, **kwargs): return Response()


def test_immutable_duplicate(tmp_path):
    source = {'url':'https://www.ncrb.gov.in/example.pdf', 'format':'pdf'}
    a = acquire(source, session=Session(), store=tmp_path)
    b = acquire(source, session=Session(), store=tmp_path)
    assert a['sha256'] == b['sha256'] and b['duplicate'] and len(list(tmp_path.glob('*.pdf'))) == 1
    assert a['retrievedAt'] == b['retrievedAt']


def test_timeout_bounded(monkeypatch, tmp_path):
    calls = []
    class TimeoutSession:
        def get(self, *a, **k): calls.append(k['timeout']); raise requests.Timeout()
    monkeypatch.setattr('phase5.acquisition.time.sleep', lambda _: None)
    with pytest.raises(requests.Timeout): acquire({'url':'https://www.ncrb.gov.in/x', 'format':'pdf'}, session=TimeoutSession(), store=tmp_path)
    assert calls == [(10,40), (10,40)]


def test_redirect_cannot_escape(tmp_path):
    class RedirectSession:
        def get(self, *a, **k):
            r = Response(); r.status_code = 302; r.headers = {'Location':'https://attacker.invalid/x'}; return r
    with pytest.raises(ValueError): acquire({'url':'https://www.ncrb.gov.in/x', 'format':'pdf'}, session=RedirectSession(), store=tmp_path)


@pytest.mark.parametrize('raw,expected', [('1,234',1234), ('0',0), ('NA',None), ('-',None)])
def test_counts_and_missing(raw, expected): assert number(raw, count=True) == expected


@pytest.mark.parametrize('raw', ['NaN','Infinity','-1','1.2','oops'])
def test_invalid_counts(raw):
    with pytest.raises(ValueError): number(raw, count=True)


def test_csv_multiline_headers():
    assert csv_rows(b'Year,,Cases\nState,UT,2024\nDelhi,,"1,234"\n')[-1] == ['Delhi','','1,234']


def test_excel_merged_headers_and_cached_cells(tmp_path):
    path = tmp_path/'fixture.xlsx'
    xml = '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData><row r="1"><c r="A1" t="inlineStr"><is><t>Cases</t></is></c><c r="B1"/></row><row r="2"><c r="A2"><v>2023</v></c><c r="B2"><v>2024</v></c></row></sheetData><mergeCells><mergeCell ref="A1:B1"/></mergeCells></worksheet>'
    with zipfile.ZipFile(path,'w') as z: z.writestr('xl/worksheets/sheet1.xml',xml)
    assert excel_rows(path) == [['Cases','Cases'],['2023','2024']]


@pytest.mark.parametrize('name', ['A&N Islands','D&N Haveli and Daman & Diu','Delhi','Jammu & Kashmir','Telangana','Ladakh'])
def test_source_aliases(name): assert alias(name)['id'].startswith('ci:j:')


def test_real_extraction_and_national_reconciliation():
    data = extract()
    assert data['total']['national'][:3] == [5824946,6241569,5885867]
    assert data['women']['national'][:3] == [445256,448211,441534]
    assert data['cyber']['national'][:3] == [65893,86420,101928]
    assert all(len(data[k]['rows']) == 36 for k in ('total','women','cyber','ipc-bns','sll'))


def test_plan_retains_historical_and_versions_classification():
    from phase4.plan import build_plan as old
    baseline = old(); plan = build_plan()
    nodes = {n['properties']['id']:n for n in plan['nodes']}
    assert all(nodes[n['properties']['id']] == n for n in baseline['nodes'])
    assert sum(n['label']=='DatasetRevision' for n in plan['nodes']) == 2
    assert not any('crime2024' in n['properties'] for n in plan['nodes'])
    women_rates = [n['properties'] for n in plan['nodes'] if n['properties'].get('denominatorDefinition') == 'female population']
    assert len(women_rates) == 36 and all(p['denominatorReferenceYear'] == 2024 for p in women_rates)


def test_tampering_cannot_publish():
    from recovery.assets import content_hash
    p = build_plan(); q = copy.deepcopy(p)
    o = next(n['properties'] for n in q['nodes'] if n['label']=='CrimeObservation')
    o['value'] = -1
    q['planSha256'] = content_hash({k:v for k,v in q.items() if k!='planSha256'})
    with pytest.raises(ValueError): validate_plan(q)


def test_source_revision_diff_distinguishes_layout_and_counts():
    from phase5.revisions import compare_normalized
    old = {'total':{'rows':[{'jurisdictionId':'fixture-only','values':[1,2]}],'rawText':'a'}}
    layout = copy.deepcopy(old); layout['total']['rawText'] = 'different layout'
    assert compare_normalized(old,layout)['sourceOrExtractionChanged']
    assert not compare_normalized(old,layout)['statisticalChange']
    changed = copy.deepcopy(layout); changed['total']['rows'][0]['values'][1] = 3
    diff = compare_normalized(old,changed)
    assert diff['statisticalChange'] and len(diff['changedCells']) == 1


def test_source_id_cannot_escape_storage(tmp_path):
    with pytest.raises(ValueError): acquire({'id':'../../escape','url':'https://www.ncrb.gov.in/a','format':'pdf'}, session=Session(), store=tmp_path)
