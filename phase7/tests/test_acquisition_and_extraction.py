"""Tests for demographic source validation, extraction, reconciliation, and coverage."""
import gzip
import pytest

from phase7.acquisition import load_local_acquired, load_registry, signature, trusted
from phase7.extraction import extract_all
from phase7.plan import build_demographic_plan


def test_trusted_hosts_and_signatures():
    assert trusted("https://population.un.org/wpp/test.csv.gz").startswith("https://")
    assert trusted("https://www.mohfw-dohfw.gov.in/static/test.pdf").startswith("https://")
    for bad in (
        "http://population.un.org/wpp/test.csv.gz",
        "https://worldometers.info/world-population/india-population/",
        "https://user:pass@population.un.org/test.csv.gz",
        "https://population.un.org:8443/test.csv.gz",
    ):
        with pytest.raises(ValueError):
            trusted(bad)

    with pytest.raises(ValueError):
        signature(b"<html>not a pdf</html>", "pdf")
    with pytest.raises(ValueError):
        signature(b"<!doctype html><html></html>", "csv")
    with pytest.raises(ValueError):
        signature(b"not-gzip", "csv.gz")
    gz_valid = gzip.compress(b"Time,TPopulation1Jan\n2026,1470295.711\n")
    signature(gz_valid, "csv.gz")
    load_registry()


def test_mohfw_and_un_wpp_extraction_and_reconciliation():
    entries = load_local_acquired()
    assert len(entries) == 2
    bundle = extract_all(persist=False, entries=entries)
    mohfw = bundle["series"]["mohfw-ncp-2020"]
    assert len(mohfw["pointsByScope"]) == 37  # national + 36 jurisdictions
    assert len(mohfw["pointsByScope"]["national"]) == 78  # 26 years * 3 dates (Mar/Jul/Oct)
    assert mohfw["reconciliation"]["table-11"]["maxNationalVsStateSumDiffThousands"] <= 10
    if mohfw["ncrb2024Comparison"]["checked"]:
        assert mohfw["ncrb2024Comparison"]["maxDiffLakh"] <= 0.15

    # Coverage qualifications must honestly reflect report methodology
    assert mohfw["pointsByScope"]["arunachal pradesh"][0]["coverageQualification"] == "grouped-cohort-prorated"
    assert mohfw["pointsByScope"]["ladakh"][0]["coverageQualification"] == "residual-cohort-projection"
    assert mohfw["pointsByScope"]["dadra & nagar haveli and daman & diu"][0]["coverageQualification"] == "boundary-mapped-merged-ut"
    assert mohfw["pointsByScope"]["bihar"][0]["coverageQualification"] == "independent-cohort-projection"
    assert mohfw["pointsByScope"]["goa"][0]["coverageQualification"] == "mathematical-exponential-projection"

    # Merged UT 2024-07-01 equals Daman & Diu (627k) + Dadra & Nagar Haveli (760k) = 1,387,000
    dnh_dd_2024 = next(p for p in mohfw["pointsByScope"]["dadra & nagar haveli and daman & diu"] if p["referenceDate"].startswith("2024-07-01"))
    assert dnh_dd_2024["value"] == 1387000

    un_wpp = bundle["series"]["un-wpp-2024-medium"]
    assert len(un_wpp["pointsByScope"]["national"]) == 53  # 2011..2037 Jan 1 + 2011..2036 Jul 1
    assert un_wpp["pointsByScope"]["national"][0]["referenceDate"] == "2011-01-01T00:00:00+00:00"


def test_deterministic_plan_counts_and_validation():
    plan = build_demographic_plan()
    assert len(plan["nodes"]) == 2984
    assert len(plan["relationships"]) == 11799
    assert plan["demographicRevisionId"].startswith("ci7:revision:")
