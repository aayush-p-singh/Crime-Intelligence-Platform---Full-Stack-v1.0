from phase6.layout import signature


def test_statistics_and_whitespace_changes_preserve_reviewed_structure():
    source={'id':'total','reportingYears':[2022,2023,2024]}
    original='TABLE 1A.3 2022-2024\nPopulation (lakh) Rate Chargesheet %\n1 Delhi 100 200 300 1.0 20.0 80.0\nTOTAL ALL INDIA 100 200 300 1.0 20.0 80.0'
    revised=original.replace('100 200 300','101 201 301').replace(' Rate ','  Rate   ')
    assert signature(original,source)==signature(revised,source)


def test_changed_headers_and_methodology_are_not_formatting_only():
    source={'id':'total','reportingYears':[2022,2023,2024]}
    header='TABLE 1A.3 2022-2024 Population (lakh) Rate Chargesheet %'
    assert signature(header,source)!=signature(header.replace('Chargesheet','Arrests'),source)
    method={'id':'methodology','reportingYears':[2022,2023,2024]}
    assert signature('Projection method July 2020',method)!=signature('Projection method July 2021',method)
