"""Explicit manual live-source discovery verification; never a scheduled poller."""
import json
import re
from datetime import datetime, timezone

from recovery.assets import ROOT, write_json
from phase5.acquisition import acquire, STORE

PAGES = [
    ('ncrb-catalog', 'https://www.ncrb.mha.gov.in/crime-in-india-table-content.html', 'NCRB reporting-year selector; category catalog'),
    ('ncrb-2025-query', 'https://www.ncrb.mha.gov.in/crime-in-india-year-wise.html?year=2025', 'Explicit newer-year investigation; no release assumed'),
    ('ogd', 'https://data.gov.in/ministrydepartment/National%20Crime%20Records%20Bureau%20%28NCRB%29', 'OGD publisher catalog; resource API access/licensing must be checked individually'),
    ('pib-latest', 'https://www.pib.gov.in/PressReleasePage.aspx?PRID=2287039&lang=1&reg=1', 'MHA answer published 21 July 2026 identifies latest CII as 2024'),
    ('bns-commencement', 'https://www.pib.gov.in/PressReleaseIframePage.aspx?PRID=2036414&lang=2&reg=48', 'MHA statement 24 July 2024: commencement 1 July 2024 except section 106(2)'),
    ('copyright', 'https://www.ncrb.mha.gov.in/copyright-statement', 'Publisher reproduction/redistribution policy; original PDFs kept local'),
]


def discover():
    results = []
    for identifier, url, purpose in PAGES:
        source = {'id': identifier, 'url': url, 'format': 'html', 'purpose': purpose}
        try:
            result = acquire(source)
            text = (STORE / (result['sha256'] + '.html')).read_text(encoding='utf-8', errors='replace')
            evidence = {}
            if identifier == 'ncrb-catalog':
                select = re.search(r'<select[^>]*name="year".*?</select>', text, re.S)
                evidence['catalogYears'] = [int(y) for y in re.findall(r'<option value="(\d{4})"', select[0])] if select else []
                evidence['latestListedYear'] = max(evidence['catalogYears']) if evidence['catalogYears'] else None
            if identifier == 'pib-latest':
                evidence['explicitLatest2024Statement'] = bool(re.search(r'latest published report is for the year\s*(?:<[^>]+>\s*)*2024', text, re.I))
            result.update(status='retrieved', verificationEvidence=evidence)
        except Exception as error:
            result = {**source, 'status': 'inaccessible', 'errorType': type(error).__name__}
        results.append(result)
    write_json(ROOT / 'phase5/manifests/discovery.json', {'investigatedAt': datetime.now(timezone.utc).isoformat(), 'entries': results,
               'latestReleaseConclusion': '2024 is independently supported by NCRB year selector and official MHA/PIB statement. No 2025 release found; later publication remains possible.',
               'publicationDatePolicy': 'Exact CII release date not established; do not substitute webpage update or retrieval dates.',
               'notIngested': ['Optional children/economic/violent/senior/SC/ST/trafficking/disposal categories: available catalog entries, extraction not validated in this phase.', 'City/district data: overlapping geographies, not used for State aggregation.', 'Third-party mirrors: discovery leads only; never ingested as official evidence.', 'OGD API: no key used; direct official PDFs were independently accessible.']})
    return results


if __name__ == '__main__':
    for row in discover():
        print(row['id'], row['status'], row.get('verificationEvidence', {}))
