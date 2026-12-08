import copy
import csv
import json
import math
from pathlib import Path
import subprocess
import sys

import pytest

from recovery.assets import BACKEND, BASELINE, content_hash, verify_originals
from recovery.data import (BOUNDARY_MISMATCH, EXPECTED_NAMES, build_bundle, generate, lakh_to_persons,
                           load_bundle, normalize, number, parse_raw, parse_census, validate_bundle)
from recovery.graph import run_loader, validate_target


@pytest.fixture
def bundle():
    return build_bundle()[0]


def test_original_hashes():
    assert verify_originals() == BASELINE


@pytest.mark.parametrize("source", ["ipc_sll_statewise.csv", "women_crime_statewise.csv"])
def test_raw_fragmented_headers_split_ut_and_coverage(source):
    rows, lineage, national = parse_raw(BACKEND / "data" / source)
    assert set(rows) == set(EXPECTED_NAMES)
    assert len(lineage["dadra & nagar haveli and daman & diu"]) == 3
    assert all(sum(row[i] for row in rows.values()) == national[i] for i in range(3))


@pytest.mark.parametrize("alias,canonical", [
    (" 29 A&N Islands ", "andaman & nicobar islands"),
    ("D&N Haveli and Daman & Diu", "dadra & nagar haveli and daman & diu"),
    ("NCT OF DELHI", "delhi"), ("  Uttar   Pradesh ", "uttar pradesh")])
def test_alias_normalization(alias, canonical):
    assert normalize(alias) == canonical
    assert normalize(canonical) == canonical


@pytest.mark.parametrize("value", ["NaN", "Infinity", "-Infinity", "abc", "-1", "1e999"])
def test_invalid_numbers(value):
    with pytest.raises(ValueError):
        number(value)


def test_missing_is_not_zero():
    assert number("", optional=True) is None
    assert number("0", integer=True) == 0
    with pytest.raises(ValueError):
        number("")
    with pytest.raises(ValueError):
        number("1.5", integer=True)


def test_population_units():
    assert lakh_to_persons(530.3) == 53030000
    assert lakh_to_persons(0.7) == 70000


def test_census_explicit_level_and_total_selection():
    census = parse_census(BACKEND / "data/population_census_2011.xlsx")
    assert len(census) == 35
    assert census["andhra pradesh"]["population"] == 84580777
    assert census["dadra & nagar haveli"]["population"] + census["daman & diu"]["population"] == 586956


def test_historical_counts_and_compatibility(bundle):
    assert len(bundle["records"]) == 36
    assert sum(r["crime2020"] for r in bundle["records"]) == 6601285
    assert sum(r["crime2021"] for r in bundle["records"]) == 6096310
    assert sum(r["crime2022"] for r in bundle["records"]) == 5824946
    assert sum(r["womenCrime"] for r in bundle["records"]) == 445256
    assert all(r["totalCrime"] == r["crime2022"] and "riskLevel" not in r for r in bundle["records"])


def test_missing_women_source_recovery(bundle):
    rows = {r["name"]: r for r in bundle["records"]}
    for name, count in [("andaman & nicobar islands", 178), ("dadra & nagar haveli and daman & diu", 126)]:
        assert rows[name]["womenCrime"] == count
        assert rows[name]["womenCrimePercent"] == count / rows[name]["crime2022"] * 100
        assert "legacyRiskScore" not in rows[name]
    _, quality, _, _ = build_bundle()
    assert quality["original_processed_women_total"] == 444952
    assert quality["recovered_women_count"] == 304


def test_missing_population_and_boundaries(bundle):
    for record in bundle["records"]:
        if record["name"] in {"telangana", "ladakh"}:
            assert "population2011" not in record and "crimePer100k" not in record
        if record["name"] in BOUNDARY_MISMATCH:
            assert "population2011" in record and "crimePer100k" not in record
            assert "CENSUS_2011_BOUNDARY_INCOMPATIBLE_WITH_2022" in record["dataQuality"]


def test_reproducible_output(tmp_path, bundle):
    assert generate(tmp_path) == bundle
    assert load_bundle(tmp_path / "historical-recovery.json") == bundle
    before = {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    generate(tmp_path)
    assert {p.name: p.read_bytes() for p in tmp_path.iterdir()} == before


@pytest.mark.parametrize("alteration", ["duplicate", "nonfinite", "compatibility", "extra", "checksum"])
def test_invalid_input_rejected_before_connection(tmp_path, bundle, monkeypatch, alteration):
    changed = copy.deepcopy(bundle)
    row = changed["records"][0]
    if alteration == "duplicate":
        changed["records"][1] = row
    elif alteration == "nonfinite":
        row["crimeRate"] = float("nan")
    elif alteration == "compatibility":
        row["totalCrime"] += 1
    elif alteration == "extra":
        row["unapprovedField"] = 1
    else:
        changed["content_sha256"] = "0" * 64
    if alteration != "nonfinite" and alteration != "checksum":
        changed["content_sha256"] = content_hash({k: v for k, v in changed.items() if k != "content_sha256"})
    path = tmp_path / "invalid.json"
    path.write_text(json.dumps(changed), encoding="utf-8")
    monkeypatch.setattr("recovery.graph.connect", lambda _: pytest.fail("Invalid input attempted database connection"))
    with pytest.raises(ValueError):
        run_loader(path, apply=True, config_path=tmp_path / "never-used.local.json")


def test_default_dry_run_has_no_connection(tmp_path, monkeypatch):
    generate(tmp_path)
    monkeypatch.setattr("recovery.graph.connect", lambda _: pytest.fail("Dry-run unexpectedly connected"))
    result = run_loader(tmp_path / "historical-recovery.json")
    assert result["writes"] is False and result["target_checked"] is False
    with pytest.raises(ValueError):
        run_loader(tmp_path / "historical-recovery.json", apply=True)


@pytest.mark.parametrize("uri", ["neo4j+s://example.invalid", "bolt://example.invalid:7687", "bolt://0.0.0.0:7687",
                                "bolt://localhost:7687", "bolt://127.0.0.1:7687", "bolt://user:secret@127.0.0.1:17687"])
def test_unintended_targets_rejected(uri, tmp_path, monkeypatch):
    from recovery.assets import write_json
    from recovery.graph import MARKER, SERVER_VERSION
    monkeypatch.setattr("recovery.graph.LOCAL", tmp_path)
    home = tmp_path / "neo4j" / "test"
    write_json(home / "recovery-instance.json", {"environment": MARKER, "instance_id": "unit-test",
               "bolt_port": 17687, "server_version": SERVER_VERSION, "role": "test"})
    config = {"environment": MARKER, "home": str(home), "instance_id": "unit-test", "role": "test",
              "uri": "bolt://127.0.0.1:17687", "database": "neo4j", "database_id": "unit-db-id",
              "username": "neo4j", "password": "test-only"}
    assert validate_target(config) == config
    config["uri"] = uri
    with pytest.raises(ValueError):
        validate_target(config)


def test_original_importer_fail_closed():
    result = subprocess.run([sys.executable, "-I", "-S", "-B", str(BACKEND / "graph/import_data.py")], capture_output=True, text=True)
    assert result.returncode != 0
    assert "Legacy destructive importer disabled" in result.stderr
    assert verify_originals() == BASELINE
