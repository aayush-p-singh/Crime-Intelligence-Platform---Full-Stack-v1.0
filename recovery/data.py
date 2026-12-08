"""Deterministic reconciliation. Original files are read, never rewritten."""
import csv
import math
import re
import zipfile
import xml.etree.ElementTree as ET
from decimal import Decimal, InvalidOperation

from recovery.assets import ARTIFACTS, BACKEND, DATASET_ID, content_hash, verify_originals, write_json

EXPECTED_NAMES = (
    "andhra pradesh", "arunachal pradesh", "assam", "bihar", "chhattisgarh", "goa",
    "gujarat", "haryana", "himachal pradesh", "jharkhand", "karnataka", "kerala",
    "madhya pradesh", "maharashtra", "manipur", "meghalaya", "mizoram", "nagaland",
    "odisha", "punjab", "rajasthan", "sikkim", "tamil nadu", "telangana", "tripura",
    "uttar pradesh", "uttarakhand", "west bengal", "andaman & nicobar islands",
    "chandigarh", "dadra & nagar haveli and daman & diu", "delhi", "jammu & kashmir",
    "ladakh", "lakshadweep", "puducherry",
)
ALIASES = {
    "a&n islands": "andaman & nicobar islands",
    "andaman and nicobar islands": "andaman & nicobar islands",
    "d&n haveli and daman & diu": "dadra & nagar haveli and daman & diu",
    "dadra and nagar haveli and daman and diu": "dadra & nagar haveli and daman & diu",
    "nct of delhi": "delhi",
}
BOUNDARY_MISMATCH = {"andhra pradesh", "jammu & kashmir"}
MISSING_POPULATION = {"telangana", "ladakh"}
RECOVER_WOMEN = {"andaman & nicobar islands": 178, "dadra & nagar haveli and daman & diu": 126}
TOTALS = {"crime2020": 6601285, "crime2021": 6096310, "crime2022": 5824946, "womenCrime": 445256}
SOURCE_FIELDS = {
    "name": "processed.State + validated raw jurisdiction aliases",
    "crime2020": "raw IPC/SLL 2020; reconciled with processed.Crime_2020",
    "crime2021": "raw IPC/SLL 2021; reconciled with processed.Crime_2021",
    "crime2022": "raw IPC/SLL 2022; reconciled with processed.Crime_2022",
    "totalCrime": "crime2022: owner-approved compatibility alias, not original database proof",
    "population2022": "raw IPC/SLL projected 2022 population, LAKH (legacy unit)",
    "population2022Persons": "population2022 * 100000; projection, not current population",
    "crimeRate": "raw IPC/SLL published 2022 rate; not independently official-source-certified",
    "chargesheetRate": "raw IPC/SLL published 2022 chargesheet rate (%)",
    "womenCrime": "raw women-crime 2022; restores 178 and 126 missing processed counts",
    "womenCrimePercent": "100 * womenCrime / crime2022, same 2022 reference period",
    "population2011": "retained processed Census join; boundary-qualified, unavailable for Telangana/Ladakh",
    "crimePer100k": "100000 * crime2022 / population2011; omitted for incompatible/missing denominator",
    "legacyRiskLabel": "processed.Risk_Level; unvalidated legacy metadata only",
    "legacyRiskScore": "processed.Risk_Score if present; never imputed or used as riskLevel",
}


def normalize(name):
    key = " ".join(str(name).strip().lower().split())
    key = re.sub(r"^\d+\s*", "", key)
    return ALIASES.get(key, key)


def number(text, *, integer=False, optional=False):
    if text is None or str(text).strip() == "":
        if optional:
            return None
        raise ValueError("Required number unavailable")
    try:
        value = Decimal(str(text))
    except InvalidOperation as error:
        raise ValueError("Invalid numeric input") from error
    if not value.is_finite() or value < 0:
        raise ValueError("Nonfinite or negative numeric input")
    if integer:
        if value != value.to_integral_value():
            raise ValueError("Expected integral count")
        return int(value)
    result = float(value)
    if not math.isfinite(result):
        raise ValueError("Numeric overflow")
    return result


def lakh_to_persons(value):
    return number(Decimal(str(value)) * 100000, integer=True)


def parse_raw(path):
    """Recognize 1..36 data records and explicitly assemble the split UT row."""
    with path.open(encoding="utf-8-sig", newline="") as stream:
        physical = list(csv.reader(stream))
    records, source_rows, pending, serials = {}, {}, None, []
    national = None
    for line, row in enumerate(physical, 1):
        if len(row) != 8:
            raise ValueError(f"Unexpected raw CSV width at line {line}")
        text = row[0].strip()
        if text == "D&N Haveli and":
            if pending is not None:
                raise ValueError("Repeated split jurisdiction header")
            pending = line
            continue
        if text == "TOTAL ALL INDIA":
            if national is not None:
                raise ValueError("Duplicate national total")
            national = [number(v, integer=i < 3) for i, v in enumerate(row[2:])]
            continue
        match = re.fullmatch(r"(\d+)\s*(.*)", text)
        if not match:
            continue  # Headers, sections, total-state/UT rows and split suffix.
        serial, label = int(match[1]), match[2]
        if not 1 <= serial <= 36:
            raise ValueError("Unexpected jurisdiction serial")
        if not label:
            if serial != 31 or pending is None or line >= len(physical) or physical[line][0].strip() != "Daman & Diu":
                raise ValueError("Malformed split UT record")
            label = "D&N Haveli and Daman & Diu"
            source_rows[normalize(label)] = [pending, line, line + 1]
            pending = None
        else:
            source_rows[normalize(label)] = [line]
        name = normalize(label)
        if name not in EXPECTED_NAMES or name in records:
            raise ValueError("Unexpected or duplicate raw jurisdiction")
        serials.append(serial)
        records[name] = [number(v, integer=i < 3) for i, v in enumerate(row[2:])]
    if set(records) != set(EXPECTED_NAMES) or sorted(serials) != list(range(1, 37)) or national is None or pending:
        raise ValueError("Incomplete raw jurisdiction coverage")
    if any(sum(r[i] for r in records.values()) != national[i] for i in range(3)):
        raise ValueError("Raw annual counts do not reconcile to national total")
    return records, source_rows, national


def parse_census(path):
    """Read XLSX XML without opening Excel or evaluating workbook formulas."""
    ns = {"s": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    with zipfile.ZipFile(path) as archive:
        strings_xml = ET.fromstring(archive.read("xl/sharedStrings.xml"))
        strings = ["".join(si.itertext()) for si in strings_xml.findall("s:si", ns)]
        sheet = ET.fromstring(archive.read("xl/worksheets/sheet1.xml"))
    records = {}
    for row in sheet.findall("s:sheetData/s:row", ns)[1:]:
        cells = {}
        for cell in row.findall("s:c", ns):
            text = cell.findtext("s:v", namespaces=ns)
            cells[re.sub(r"\d", "", cell.attrib["r"])] = strings[int(text)] if cell.get("t") == "s" else text
        if cells.get("G") == "STATE" and cells.get("I") == "Total":
            name = normalize(cells["H"])
            if name in records:
                raise ValueError("Duplicate Census state Total record")
            records[name] = {"population": number(cells["K"], integer=True), "row": int(row.attrib["r"])}
    if len(records) != 35:
        raise ValueError("Unexpected Census administrative coverage")
    return records


def build_bundle():
    hashes = verify_originals()
    ipc, ipc_lines, ipc_total = parse_raw(BACKEND / "data/ipc_sll_statewise.csv")
    women, women_lines, women_total = parse_raw(BACKEND / "data/women_crime_statewise.csv")
    census = parse_census(BACKEND / "data/population_census_2011.xlsx")
    with (BACKEND / "data/processed/final_project_dataset.csv").open(encoding="utf-8", newline="") as stream:
        processed = list(csv.DictReader(stream))
    if len(processed) != 36 or {normalize(r["State"]) for r in processed} != set(EXPECTED_NAMES):
        raise ValueError("Processed jurisdiction coverage changed")
    records, corrections, provenance, missing = [], [], [], []
    original_women_total = 0
    for line, row in enumerate(processed, 2):
        name = normalize(row["State"])
        raw, wraw = ipc[name], women[name]
        for column, index in [("Crime_2020", 0), ("Crime_2021", 1), ("Crime_2022", 2),
                              ("Population_Lakh_2022", 3), ("Crime_Rate_2022", 4), ("Chargesheet_Rate_2022", 5)]:
            if number(row[column]) != raw[index]:
                raise ValueError(f"Processed/raw mismatch for {name}: {column}")
        old_women = number(row["Women_Crimes_2022"], integer=True, optional=True)
        if old_women is None:
            if name not in RECOVER_WOMEN or wraw[2] != RECOVER_WOMEN[name]:
                raise ValueError("Unexpected missing women-crime count")
            corrections.append({"name": name, "field": "womenCrime", "old": None, "new": wraw[2],
                                "reason": "Owner-approved recovery of raw 2022 reported cases", "raw_lines": women_lines[name]})
        elif old_women != wraw[2]:
            raise ValueError("Women-crime source mismatch")
        original_women_total += old_women or 0  # Sum excludes unavailable values, never writes zero.
        population = number(row["Population_2011"], integer=True, optional=True)
        if (population is None) != (name in MISSING_POPULATION):
            raise ValueError("Unexpected Census availability")
        census_rows = []
        if population is not None:
            census_names = (["dadra & nagar haveli", "daman & diu"]
                            if name == "dadra & nagar haveli and daman & diu" else [name])
            if sum(census[n]["population"] for n in census_names) != population:
                raise ValueError("Retained Census join does not reconcile")
            census_rows = [census[n]["row"] for n in census_names]
        properties = {
            "name": name, "crime2020": raw[0], "crime2021": raw[1], "crime2022": raw[2],
            "totalCrime": raw[2], "population2022": raw[3], "population2022Persons": lakh_to_persons(raw[3]),
            "crimeRate": raw[4], "chargesheetRate": raw[5], "womenCrime": wraw[2],
            "womenCrimePercent": wraw[2] / raw[2] * 100,
            "recoveryId": "cip-state-" + content_hash(name)[:24], "recoveryDataset": DATASET_ID,
            "crimeReferenceYears": [2020, 2021, 2022], "crimeRateReferenceYear": 2022,
            "womenCrimeReferenceYear": 2022, "population2022ReferenceYear": 2022,
            "population2022Unit": "lakh", "population2011ReferenceYear": 2011,
            "sourceVerification": "retained-repository-only-not-independently-certified",
            "legacyRiskLabel": row["Risk_Level"],
        }
        flags = ["LEGACY_RISK_UNVALIDATED", "REPOSITORY_SOURCE_ONLY"]
        unavailable = ["riskLevel"]
        if population is not None:
            properties["population2011"] = population
        else:
            unavailable.append("population2011")
            flags.append("CENSUS_POPULATION_UNAVAILABLE")
        old_rate = number(row["Crime_per_100k"], optional=True)
        if name in BOUNDARY_MISMATCH:
            flags.append("CENSUS_2011_BOUNDARY_INCOMPATIBLE_WITH_2022")
            corrections.append({"name": name, "field": "crimePer100k", "old": old_rate, "new": None,
                                "reason": "Suppressed incompatible 2011 geographic denominator"})
        elif population is not None:
            derived = raw[2] / population * 100000
            if old_rate is None or not math.isclose(old_rate, derived, rel_tol=1e-8):
                raise ValueError("Unexpected historical derived rate")
            properties["crimePer100k"] = derived
        if "crimePer100k" not in properties:
            unavailable.append("crimePer100k")
        legacy_score = number(row["Risk_Score"], optional=True)
        if legacy_score is not None:
            properties["legacyRiskScore"] = legacy_score
        else:
            unavailable.append("legacyRiskScore")
        previous_percent = number(row["Women_Crime_%"], optional=True)
        if previous_percent is not None and not math.isclose(previous_percent, properties["womenCrimePercent"], rel_tol=1e-8):
            raise ValueError("Unexpected women-crime percentage")
        if previous_percent is None:
            corrections.append({"name": name, "field": "womenCrimePercent", "old": None,
                                "new": properties["womenCrimePercent"], "reason": "Recovered same-year numerator / crime2022 * 100"})
            flags.append("WOMEN_COUNT_RECOVERED_FROM_RAW")
        properties["dataQuality"] = sorted(flags)
        properties["unavailableProperties"] = sorted(unavailable)
        records.append(properties)
        missing.append({"name": name, "unavailable": sorted(unavailable), "flags": sorted(flags)})
        provenance.append({"name": name, "processed_line": line, "ipc_lines": ipc_lines[name], "women_lines": women_lines[name],
                           "census_sheet": "Sheet1", "census_total_population_cells": [f"K{r}" for r in census_rows]})
    if original_women_total != 444952 or women_total[2] != 445256 or women_total[2] - original_women_total != 304:
        raise ValueError("Historical women-crime reconciliation changed")
    payload = {"format_version": 1, "dataset_id": DATASET_ID, "sources": hashes, "records": records}
    payload["content_sha256"] = content_hash(payload)
    validate_bundle(payload)
    quality = {"jurisdictions": 36, "states": 28, "union_territories": 8, "relationships": 0,
               "totals": TOTALS, "raw_ipc_national_counts": ipc_total[:3],
               "original_processed_women_total": original_women_total,
               "raw_women_total": women_total[2], "recovered_women_count": 304,
               "population_unit": "lakh", "independently_officially_verified": False,
               "boundary_mismatches": sorted(BOUNDARY_MISMATCH), "records": missing}
    return payload, quality, corrections, provenance


def validate_bundle(bundle):
    if not isinstance(bundle, dict) or set(bundle) != {"format_version", "dataset_id", "sources", "records", "content_sha256"}:
        raise ValueError("Invalid recovery envelope")
    if bundle["format_version"] != 1 or bundle["dataset_id"] != DATASET_ID or bundle["sources"] != verify_originals():
        raise ValueError("Unexpected recovery source identity")
    body = {k: v for k, v in bundle.items() if k != "content_sha256"}
    if content_hash(body) != bundle["content_sha256"]:
        raise ValueError("Recovery content checksum mismatch")
    records = bundle["records"]
    if not isinstance(records, list) or len(records) != 36:
        raise ValueError("Expected exactly 36 jurisdictions")
    if {r.get("name") for r in records} != set(EXPECTED_NAMES):
        raise ValueError("Unexpected or duplicate jurisdiction")
    for record in records:
        if record.get("totalCrime") != record.get("crime2022") or "riskLevel" in record:
            raise ValueError("Invalid compatibility mapping")
        if record.get("population2022Unit") != "lakh" or record.get("population2022Persons") != lakh_to_persons(record.get("population2022")):
            raise ValueError("Invalid population unit mapping")
        for key, value in record.items():
            if value is None or isinstance(value, dict) or isinstance(value, bool):
                raise ValueError("Unsupported graph property")
            if isinstance(value, (int, float)) and (not math.isfinite(value) or value < 0):
                raise ValueError("Nonfinite or negative graph property")
            if isinstance(value, list) and any(not isinstance(v, (str, int)) or isinstance(v, bool) for v in value):
                raise ValueError("Unsupported graph list property")
        for key in ("crime2020", "crime2021", "crime2022", "womenCrime", "totalCrime", "population2022Persons"):
            if type(record.get(key)) is not int:
                raise ValueError("Count must be an integer")
    if {k: sum(r[k] for r in records) for k in TOTALS} != TOTALS:
        raise ValueError("Recovery totals mismatch")
    # Hashes alone are not trust: callers also compare to freshly derived expected data.
    return bundle


def load_bundle(path):
    import json
    bundle = json.loads(path.read_text(encoding="utf-8"))
    validate_bundle(bundle)
    expected = build_bundle()[0]
    if bundle != expected:
        raise ValueError("Input differs from approved deterministic reconstruction")
    return bundle


def generate(destination=ARTIFACTS):
    bundle, quality, corrections, provenance = build_bundle()
    destination.mkdir(parents=True, exist_ok=True)
    write_json(destination / "historical-recovery.json", bundle)
    write_json(destination / "data-quality.json", quality)
    write_json(destination / "correction-register.json", corrections)
    write_json(destination / "jurisdiction-aliases.json", {"canonical": list(EXPECTED_NAMES), "aliases": ALIASES,
               "normalization": "strip serial prefix; trim/collapse whitespace; lowercase; explicit aliases only"})
    write_json(destination / "source-to-field.json", SOURCE_FIELDS)
    write_json(destination / "source-provenance.json", {"status": "retained repository evidence only",
               "original_download_urls": None, "original_table_identifiers": None,
               "sources": bundle["sources"], "record_lineage": provenance})
    return bundle
