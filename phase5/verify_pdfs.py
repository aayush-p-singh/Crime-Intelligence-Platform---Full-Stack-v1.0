"""Check actual browser exports against selected-year database responses."""
import json
import re
from pathlib import Path

import requests
from pypdf import PdfReader
from recovery.assets import ROOT, sha256, write_json


def main():
    results = []
    for name, scope in (('national', None), ('delhi', 'delhi'), ('comparison', 'delhi|bihar')):
        r = requests.get('http://127.0.0.1:5001/api/report', params={'year':2024, **({'states':scope} if scope else {})}, timeout=30)
        r.raise_for_status()
        packet = r.json()
        path = ROOT / f'.recovery-local/phase5/{name}.pdf'
        pdf = PdfReader(path)
        text = '\n'.join(page.extract_text() for page in pdf.pages)
        compact = re.sub(r'\s+', '', text)
        assert 'Referenceperiod:2024' in compact
        assert f"2024registeredcrimes:{packet['metrics']['totalCrime']:,}" in compact
        assert f"2024reportedcrimesagainstwomen:{packet['metrics']['totalWomenCrime']:,}" in compact
        for h in packet['metrics']['history']:
            assert f"{h['year']}:{h['value']:,}registeredcrimes" in compact
        for state in packet['states']:
            assert re.sub(r'\s+', '', state['name'].upper()) in compact
            assert f"2024registeredcrimes:{state['totalCrime']:,};women-crimecases:{state['womenCrime']:,}" in compact
        assert 'www.ncrb.mha.gov.in' in text and 'IPC and BNS' in text
        assert 'not live' in text or 'No live' in text
        assert 'Source SHA-256:' in text and 'publication date' in text
        for source in packet['sourceMetadata']:
            assert source['contentSha256'] in compact
        results.append({'scope':name, 'reportingYear':2024, 'pages':len(pdf.pages), 'bytes':path.stat().st_size,
                        'sha256':sha256(path), 'matchedSelectedYearDatabaseTotals':True, 'matchedEveryStateRow':True,
                        'matchedAllAnnualHistoryTotals':True, 'sourceChecksumsAndUrlsPresent':True,
                        'classificationAndDenominatorLimitationsPresent':True})
    write_json(ROOT / 'phase5/evidence/pdf-tests.json', {'results':results, 'visualReview':'Pending rendered-page inspection'})
    print('Three actual browser PDFs match selected-year API totals, all State rows, history and source checksums.')


if __name__ == '__main__':
    main()
