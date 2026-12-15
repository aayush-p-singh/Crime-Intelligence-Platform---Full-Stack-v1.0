"""Reviewed text structure, with statistical cells excluded and semantic headers retained."""
import hashlib
import re
from pypdf import PdfReader


def signature(text,source):
    text=re.sub(r'(\d+ D&N Haveli and)\s*\n\s*(Daman & Diu)',r'\1 \2',text)
    lines=[]
    for line in text.splitlines():
        if source['id']!='methodology':
            row=re.match(r'^(\d{1,2}\s+.*?[A-Za-z&].*?)\s+((?:[\d.,]+|NA|NR|-)\s+(?:[\d.,]+|NA|NR|-).*)$',line.strip())
            if row:line=row[1]+' <statistical cells>'
            elif re.match(r'^\d+\s+20\d{2}\s+[\d.]+',line.strip()):line='<national year row> <statistical cells>'
            elif line.strip().startswith('TOTAL '):line=re.sub(r'\b\d[\d.,]*','<cell>',line)
        for year in source['reportingYears']:line=re.sub(r'\b'+str(year)+r'\b','<reporting year>',line)
        lines.append(line)
    normalized=re.sub(r'\s+',' ',' '.join(lines)).strip().lower()
    return hashlib.sha256(normalized.encode('utf-8')).hexdigest()


def check(entries,store,registry):
    for source in entries:
        path=store/(source['sha256']+'.'+source['format'])
        text='\n'.join(p.extract_text() for p in PdfReader(path).pages)
        if signature(text,source)!=registry['layoutSignatures'].get(source['id']):
            raise ValueError('Unknown table/header/definition layout; quarantine and review registry adapter')
        if source['id']=='methodology' and source['sha256']!=registry['approvedMethodologySha256']:
            raise ValueError('Changed methodology artifact needs explicit definition review')


def methodology_changed(base,entries):
    source=next((s for s in entries if s['id']=='methodology'),None)
    if source is None:return False
    active={e['target'] for e in base['relationships'] if e['type']=='BELONGS_TO_RELEASE' and e['source']==base['modernRevisionId']}
    hashes={n['properties']['contentSha256'] for n in base['nodes'] if n['label']=='SourceRelease' and n['properties']['id'] in active and n['properties'].get('url')==source['url']}
    return source['sha256'] not in hashes
