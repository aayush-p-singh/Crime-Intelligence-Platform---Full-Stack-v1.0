"""Reproducible extraction of verified NCRB single-page summary tables."""
import csv
import io
import json
import re
from decimal import Decimal, InvalidOperation
from pathlib import Path

from pypdf import PdfReader
import zipfile
import xml.etree.ElementTree as ET

from recovery.assets import ROOT, sha256, write_json, content_hash
from phase4.plan import registry

MISSING = {'', '-', '--', 'NA', 'N/A', 'NR', '…', '..'}


def number(raw, *, count=False):
    text = str(raw).strip()
    if text.upper() in MISSING:
        return None
    try:
        value = Decimal(text.replace(',', ''))
    except InvalidOperation:
        raise ValueError('Invalid numeric field') from None
    if not value.is_finite() or value < 0 or count and value != value.to_integral_value():
        raise ValueError('Invalid nonnegative/integral value')
    return int(value) if count else float(value)


def csv_rows(data):
    return list(csv.reader(io.StringIO(data.decode('utf-8-sig'))))


def validate_rate_denominators(table):
    """Published rates and populations are rounded to 0.1; never adjust source cells."""
    for row in table['rows']:
        values=row['values'];population,rate=values[-3:-1]
        if rate is None:continue
        if population is None or population<=0:
            raise ValueError('Published rate lacks a compatible positive source denominator')
        cases=values[4 if len(values)==8 else 2]
        minimum=cases/(population+0.05)
        maximum=cases/(population-0.05) if population>0.05 else float('inf')
        if rate+0.05<minimum-1e-9 or rate-0.05>maximum+1e-9:
            raise ValueError('Published rate and rounded population denominator do not reconcile')
    return table


def excel_rows(path, sheet=0):
    """No macros or external links executed; merged headers repeated explicitly."""
    ns = {'s': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
    with zipfile.ZipFile(path) as archive:
        if sum(i.file_size for i in archive.infolist()) > 100 * 1024 * 1024:
            raise ValueError('Workbook exceeds expanded size limit')
        strings = []
        if 'xl/sharedStrings.xml' in archive.namelist():
            strings = [''.join(si.itertext()) for si in ET.fromstring(archive.read('xl/sharedStrings.xml')).findall('s:si', ns)]
        xml = ET.fromstring(archive.read(f'xl/worksheets/sheet{sheet + 1}.xml'))
    def col(ref):
        n = 0
        for c in re.match('[A-Z]+', ref)[0]: n = n * 26 + ord(c) - 64
        return n - 1
    cells = {}
    for c in xml.findall('.//s:sheetData/s:row/s:c', ns):
        v = c.find('s:v', ns)
        value = v.text if v is not None else ''.join(c.itertext()) if c.get('t') == 'inlineStr' else None
        if c.get('t') == 's' and value is not None: value = strings[int(value)]
        cells[c.get('r')] = value
    for area in xml.findall('.//s:mergeCell', ns):
        first, last = area.get('ref').split(':')
        for row in range(int(re.search(r'\d+', first)[0]), int(re.search(r'\d+', last)[0]) + 1):
            for column in range(col(first), col(last) + 1):
                # Coordinates are represented as integer pairs for merged expansion.
                cells[(row, column)] = cells.get(first)
    out = []
    for row in xml.findall('.//s:sheetData/s:row', ns):
        n = int(row.get('r')); values = {}
        for c in row.findall('s:c', ns): values[col(c.get('r'))] = cells.get((n, col(c.get('r'))), cells.get(c.get('r')))
        out.append([values.get(i) for i in range(max(values, default=-1) + 1)])
    return out


def alias(name):
    value = re.sub(r'[^a-z0-9]', '', name.lower())
    alternatives = {'anislands': 'andamanandnicobarislands',
                    'andamannicobarislands': 'andamanandnicobarislands',
                    'dnhavelianddamandiu': 'dadranagarhavelianddamandiu',
                    'dnhavelianddamandiu': 'dadraandnagarhavelianddamananddiu'}
    if value in alternatives:
        value = alternatives[value]
    for j in registry():
        if value in {re.sub(r'[^a-z0-9]', '', n.lower()) for n in [j['canonicalName'], *j['aliases']]}:
            return j
    # Explicit source label for the merged UT; identity is the retained Phase 4 ID.
    if re.sub(r'[^a-z0-9]', '', name.lower()) == 'dnhavelianddamandiu':
        return next(j for j in registry() if 'haveli' in j['canonicalName'])
    if name == 'A&N Islands':
        return next(j for j in registry() if 'andaman' in j['canonicalName'])
    raise ValueError('Unresolved jurisdiction: ' + name)


def pdf_table(path, source):
    reader = PdfReader(path)
    if len(reader.pages) != 1:
        raise ValueError('Summary adapter expects exactly one source page')
    text = reader.pages[0].extract_text()
    years = source.get('reportingYears', [2022,2023,2024])
    if not re.search(r'TABLE\s*' + re.escape(source['table']) + r'\b', text) or f'{years[0]}-{years[-1]}' not in text:
        raise ValueError('Table identity or reference period mismatch')
    # Only one printed jurisdiction label wraps; retain the unmodified raw text too.
    joined = re.sub(r'(\d+ D&N Haveli and)\s*\n\s*(Daman & Diu)', r'\1 \2', text)
    width = source.get('numericColumns', 8 if source['id'] == 'ipc-bns' else 6)
    if width not in (6,8) or width == 8 and source['id'] != 'ipc-bns':
        raise ValueError('Unrecognized numeric layout')
    pattern = re.compile(r'^(\d{1,2})\s+(.+?)\s+((?:[\d.,]+|NA|NR|-)\s+(?:[\d.,]+|NA|NR|-).*)$')
    rows = []
    for line in joined.splitlines():
        match = pattern.match(line.strip())
        if not match:
            continue
        seq, label, values = match.groups()
        cells = values.split()
        if len(cells) != width:
            raise ValueError('Shifted/truncated numeric columns')
        j = alias(label)
        rows.append({'ordinal': int(seq), 'jurisdictionId': j['id'], 'name': j['canonicalName'],
                     'sourceLabel': label, 'rawCells': cells, 'values': [number(v, count=i < (5 if width == 8 else 3)) for i, v in enumerate(cells)],
                     'locator': {'table': source['table'], 'pdfPage': 1, 'row': label}})
    national = re.search(r'^TOTAL ALL INDIA\s+(.+)$', joined, re.M)
    if not national:
        raise ValueError('Missing published national row')
    cells = national[1].split()
    if len(rows) != 36 or sorted(r['ordinal'] for r in rows) != list(range(1, 37)) or len({r['jurisdictionId'] for r in rows}) != 36 or len(cells) != width:
        raise ValueError('Incomplete/duplicate jurisdiction coverage or national columns')
    totals = [number(v, count=i < (5 if width == 8 else 3)) for i, v in enumerate(cells)]
    for col in range(5 if width == 8 else 3):
        if any(r['values'][col] is None for r in rows) or sum(r['values'][col] for r in rows) != totals[col]:
            raise ValueError('National count reconciliation failed')
    return {'sourceId': source['id'], 'sourceSha256': source['sha256'], 'rows': rows,
            'national': totals, 'rawText': text, 'reconciliation': '36 jurisdiction sums equal printed national counts'}


def extract(*, persist=True, entries=None, store=None):
    entries = entries if entries is not None else json.loads((ROOT / 'phase5/manifests/acquisition.json').read_text(encoding='utf-8'))
    store = Path(store) if store is not None else ROOT / '.recovery-local/phase5/sources'
    output = {}
    for source in entries:
        if source['id'] not in ('total', 'ipc-bns', 'sll', 'women', 'cyber'):
            continue
        path = store / (source['sha256'] + '.pdf')
        if source['status'] != 'downloaded' or sha256(path) != source['sha256']:
            raise ValueError('Immutable source integrity failure')
        output[source['id']] = validate_rate_denominators(pdf_table(path, source))
    if set(output) != {'total', 'ipc-bns', 'sll', 'women', 'cyber'}:
        raise ValueError('Missing required official table')
    for yearcol in (0, 1, 2):
        for total, ipc, sll in zip(output['total']['rows'], output['ipc-bns']['rows'], output['sll']['rows']):
            ipc_col = 4 if yearcol == 2 and len(ipc['values']) == 8 else yearcol
            if total['jurisdictionId'] != ipc['jurisdictionId'] or total['jurisdictionId'] != sll['jurisdictionId'] or total['values'][yearcol] != ipc['values'][ipc_col] + sll['values'][yearcol]:
                raise ValueError('IPC/BNS plus SLL partition reconciliation failed')
    # Reference national table is an independent second table within the publication.
    src = next(s for s in entries if s['id'] == 'national')
    path = store / (src['sha256'] + '.pdf')
    if sha256(path) != src['sha256']:
        raise ValueError('National source checksum mismatch')
    text = PdfReader(path).pages[0].extract_text()
    national_rows = []
    for line in text.splitlines():
        m = re.match(r'^\d\s+(20\d{2})\s+([\d.]+)\s+(\d+)\s+(\d+)\s+(\d+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)', line)
        if m:
            national_rows.append({'year': int(m[1]), 'populationLakh': number(m[2]), 'ipc': number(m[3], count=True), 'sll': number(m[4], count=True), 'total': number(m[5], count=True), 'crimeRate': number(m[8])})
    if len(national_rows) != 3 or [r['year'] for r in national_rows] != src.get('reportingYears',[2022,2023,2024]) or [r['total'] for r in national_rows] != output['total']['national'][:3]:
        raise ValueError('Independent Table 1.1 reconciliation failed')
    output['national'] = national_rows
    if not persist:
        return output
    path = ROOT / '.recovery-local/phase5/normalized/official.json'
    if path.exists():
        digest = sha256(path)
        version = path.with_name(digest + '.json')
        if not version.exists():
            with version.open('xb') as stream:
                stream.write(path.read_bytes())
    write_json(path, output)
    write_json(ROOT / 'phase5/manifests/normalized.json', {'sha256': sha256(path), 'contentSha256': content_hash(output), 'artifact': 'owner-local:normalized/official.json', 'transformation': 'ncrb-summary-pdf-v1', 'sources': {k: v['sourceSha256'] for k, v in output.items() if k != 'national'}, 'years': [r['year'] for r in national_rows], 'coverage': 36})
    write_json(ROOT / 'phase5/evidence/reconciliation.json', {'tables': {k: {'nationalCounts': v['national'][:5 if k == 'ipc-bns' else 3], 'jurisdictions': len(v['rows']), 'status': v['reconciliation']} for k, v in output.items() if k != 'national'}, 'independentNationalTable': national_rows, 'ipcPlusSllPartition': 'passed', 'criticalConflicts': []})
    return output


if __name__ == '__main__':
    data = extract()
    print(json.dumps({k: v['national'] for k, v in data.items() if k != 'national'}))
