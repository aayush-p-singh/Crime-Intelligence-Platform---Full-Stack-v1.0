"""Deterministic extraction and reconciliation of MoHFW 2011-2036 and UN WPP 2024 datasets."""
import csv
import gzip
import json
import re
from pathlib import Path

from pypdf import PdfReader

from phase4.plan import registry as jurisdiction_registry
from phase7.acquisition import STORE, load_local_acquired
from recovery.assets import ROOT, content_hash, sha256, write_json

MOHFW_PAGES = [
    ["INDIA", "JAMMU & KASHMIR (UT)", "HIMACHAL PRADESH"],
    ["PUNJAB", "HARYANA", "NCT OF DELHI"],
    ["RAJASTHAN", "UTTAR PRADESH", "BIHAR"],
    ["ASSAM", "WEST BENGAL", "JHARKHAND"],
    ["ODISHA", "CHHATTISGARH", "MADHYA PRADESH"],
    ["GUJARAT", "MAHARASHTRA", "ANDHRA PRADESH"],
    ["KARNATAKA", "KERALA", "TAMIL NADU"],
    ["CHANDIGARH", "UTTARAKHAND", "SIKKIM"],
    ["ARUNACHAL PRADESH", "NAGALAND", "MANIPUR"],
    ["MIZORAM", "TRIPURA", "MEGHALAYA"],
    ["DAMAN & DIU", "DADRA & NAGAR HAVELI", "GOA"],
    ["LAKSHADWEEP", "PUDUCHERRY", "ANDAMAN & NICOBAR ISLANDS"],
    ["TELANGANA", "LADAKH"],
]

MOHFW_TABLES = (
    ("table-8", "1st March", "03-01", 50),
    ("table-11", "1st July", "07-01", 89),
    ("table-14", "1st October", "10-01", 128),
)

JURISDICTION_TO_MOHFW = {
    "andhra pradesh": ["ANDHRA PRADESH"],
    "arunachal pradesh": ["ARUNACHAL PRADESH"],
    "assam": ["ASSAM"],
    "bihar": ["BIHAR"],
    "chhattisgarh": ["CHHATTISGARH"],
    "goa": ["GOA"],
    "gujarat": ["GUJARAT"],
    "haryana": ["HARYANA"],
    "himachal pradesh": ["HIMACHAL PRADESH"],
    "jharkhand": ["JHARKHAND"],
    "karnataka": ["KARNATAKA"],
    "kerala": ["KERALA"],
    "madhya pradesh": ["MADHYA PRADESH"],
    "maharashtra": ["MAHARASHTRA"],
    "manipur": ["MANIPUR"],
    "meghalaya": ["MEGHALAYA"],
    "mizoram": ["MIZORAM"],
    "nagaland": ["NAGALAND"],
    "odisha": ["ODISHA"],
    "punjab": ["PUNJAB"],
    "rajasthan": ["RAJASTHAN"],
    "sikkim": ["SIKKIM"],
    "tamil nadu": ["TAMIL NADU"],
    "telangana": ["TELANGANA"],
    "tripura": ["TRIPURA"],
    "uttar pradesh": ["UTTAR PRADESH"],
    "uttarakhand": ["UTTARAKHAND"],
    "west bengal": ["WEST BENGAL"],
    "andaman & nicobar islands": ["ANDAMAN & NICOBAR ISLANDS"],
    "chandigarh": ["CHANDIGARH"],
    "dadra & nagar haveli and daman & diu": ["DAMAN & DIU", "DADRA & NAGAR HAVELI"],
    "delhi": ["NCT OF DELHI"],
    "jammu & kashmir": ["JAMMU & KASHMIR (UT)"],
    "ladakh": ["LADAKH"],
    "lakshadweep": ["LAKSHADWEEP"],
    "puducherry": ["PUDUCHERRY"],
}

COVERAGE_QUALIFICATIONS = {
    "andhra pradesh": ("independent-cohort-projection", "Cohort Component Method (recast 2011 base + SRS)"),
    "assam": ("independent-cohort-projection", "Cohort Component Method"),
    "bihar": ("independent-cohort-projection", "Cohort Component Method"),
    "chhattisgarh": ("independent-cohort-projection", "Cohort Component Method"),
    "gujarat": ("independent-cohort-projection", "Cohort Component Method"),
    "haryana": ("independent-cohort-projection", "Cohort Component Method"),
    "himachal pradesh": ("independent-cohort-projection", "Cohort Component Method"),
    "jharkhand": ("independent-cohort-projection", "Cohort Component Method"),
    "karnataka": ("independent-cohort-projection", "Cohort Component Method"),
    "kerala": ("independent-cohort-projection", "Cohort Component Method"),
    "madhya pradesh": ("independent-cohort-projection", "Cohort Component Method"),
    "maharashtra": ("independent-cohort-projection", "Cohort Component Method"),
    "odisha": ("independent-cohort-projection", "Cohort Component Method"),
    "punjab": ("independent-cohort-projection", "Cohort Component Method"),
    "rajasthan": ("independent-cohort-projection", "Cohort Component Method"),
    "tamil nadu": ("independent-cohort-projection", "Cohort Component Method"),
    "telangana": ("independent-cohort-projection", "Cohort Component Method (recast 2011 base + SRS)"),
    "uttar pradesh": ("independent-cohort-projection", "Cohort Component Method"),
    "uttarakhand": ("independent-cohort-projection", "Cohort Component Method"),
    "west bengal": ("independent-cohort-projection", "Cohort Component Method"),
    "delhi": ("independent-cohort-projection", "Cohort Component Method (NCT of Delhi)"),
    "jammu & kashmir": ("independent-cohort-projection", "Cohort Component Method (J&K UT)"),
    "ladakh": ("residual-cohort-projection", "Residual of J&K (State) minus J&K (UT) Cohort Component projections"),
    "arunachal pradesh": ("grouped-cohort-prorated", "Combined 7-state North-East (excl. Assam) Cohort Component projection prorated using constant Census 2011 shares"),
    "manipur": ("grouped-cohort-prorated", "Combined 7-state North-East (excl. Assam) Cohort Component projection prorated using constant Census 2011 shares"),
    "meghalaya": ("grouped-cohort-prorated", "Combined 7-state North-East (excl. Assam) Cohort Component projection prorated using constant Census 2011 shares"),
    "mizoram": ("grouped-cohort-prorated", "Combined 7-state North-East (excl. Assam) Cohort Component projection prorated using constant Census 2011 shares"),
    "nagaland": ("grouped-cohort-prorated", "Combined 7-state North-East (excl. Assam) Cohort Component projection prorated using constant Census 2011 shares"),
    "sikkim": ("grouped-cohort-prorated", "Combined 7-state North-East (excl. Assam) Cohort Component projection prorated using constant Census 2011 shares"),
    "tripura": ("grouped-cohort-prorated", "Combined 7-state North-East (excl. Assam) Cohort Component projection prorated using constant Census 2011 shares"),
    "goa": ("mathematical-exponential-projection", "Least-squares exponential growth rate method"),
    "andaman & nicobar islands": ("mathematical-exponential-projection", "Least-squares exponential growth rate method"),
    "chandigarh": ("mathematical-exponential-projection", "Least-squares exponential growth rate method"),
    "lakshadweep": ("mathematical-exponential-projection", "Least-squares exponential growth rate method"),
    "puducherry": ("mathematical-exponential-projection", "Least-squares exponential growth rate method"),
    "dadra & nagar haveli and daman & diu": ("boundary-mapped-merged-ut", "Sum of separate pre-merger Daman & Diu and Dadra & Nagar Haveli columns (least-squares exponential method)"),
}


def extract_mohfw_pdf(path, source_meta):
    reader = PdfReader(path)
    expected_pages = source_meta.get("expectedPages", 270)
    if len(reader.pages) != expected_pages:
        raise ValueError(f"MoHFW PDF page count mismatch: {len(reader.pages)} != {expected_pages}")
    raw_tables = {}
    reconciliation = {}
    for table_id, date_label, mm_dd, start_page in MOHFW_TABLES:
        entities = {}
        for page_offset, names in enumerate(MOHFW_PAGES):
            pdf_page = start_page + page_offset
            text = reader.pages[pdf_page - 1].extract_text() or ""
            if date_label not in text:
                raise ValueError(f"Expected {date_label} header on PDF page {pdf_page}")
            header_area = " ".join(text.splitlines()[:8]).upper()
            for nm in names:
                if nm.split()[0] not in header_area:
                    raise ValueError(f"Missing column header {nm} on PDF page {pdf_page}")
            rows_found = 0
            for line in text.splitlines():
                match = re.match(r"^(20[1-3]\d)\s+([\d,\s]+)$", line.strip())
                if not match:
                    continue
                year = int(match.group(1))
                nums = [int(tok.replace(",", "")) for tok in match.group(2).split()]
                if len(nums) != len(names) * 3:
                    raise ValueError(f"Unexpected column width on PDF page {pdf_page} year {year}")
                rows_found += 1
                for idx, nm in enumerate(names):
                    persons_k, male_k, female_k = nums[idx * 3:(idx + 1) * 3]
                    if abs(persons_k - (male_k + female_k)) > 1:
                        raise ValueError(f"Sex sum mismatch for {nm} {year} on PDF page {pdf_page}")
                    entities.setdefault(nm, {})[year] = {
                        "personsThousands": persons_k,
                        "maleThousands": male_k,
                        "femaleThousands": female_k,
                        "pdfPage": pdf_page,
                        "table": table_id,
                    }
            if rows_found != 26:
                raise ValueError(f"Expected 26 annual rows (2011-2036) on PDF page {pdf_page}, got {rows_found}")
        # Verify sum of all 37 State/UT columns reconciles to printed INDIA column within thousand-rounding.
        max_diff = 0
        for year in range(2011, 2037):
            india_k = entities["INDIA"][year]["personsThousands"]
            states_k = sum(entities[nm][year]["personsThousands"] for nm in entities if nm != "INDIA")
            diff = abs(india_k - states_k)
            if diff > 15:
                raise ValueError(f"MoHFW {table_id} national/state sum discrepancy in {year}: {diff}k")
            max_diff = max(max_diff, diff)
        raw_tables[mm_dd] = entities
        reconciliation[table_id] = {"referenceMonthDay": mm_dd, "entities": len(entities), "maxNationalVsStateSumDiffThousands": max_diff}

    jurisdictions = jurisdiction_registry()
    by_name = {j["canonicalName"]: j for j in jurisdictions}
    if set(by_name) != set(JURISDICTION_TO_MOHFW):
        raise ValueError("Jurisdiction mapping mismatch")

    series_points = {"national": []}
    for mm_dd in ("03-01", "07-01", "10-01"):
        for year in range(2011, 2037):
            cell = raw_tables[mm_dd]["INDIA"][year]
            series_points["national"].append({
                "jurisdictionId": "ci:country:IN",
                "jurisdictionName": "india",
                "referenceYear": year,
                "referenceDate": f"{year}-{mm_dd}T00:00:00+05:30",
                "value": cell["personsThousands"] * 1000,
                "maleValue": cell["maleThousands"] * 1000,
                "femaleValue": cell["femaleThousands"] * 1000,
                "originalValue": cell["personsThousands"],
                "originalUnit": "thousands",
                "coverageQualification": "national-aggregate",
                "coverageDescription": "Official All-India projection total",
                "sourceLocator": {"table": cell["table"], "pdfPage": cell["pdfPage"], "column": "INDIA", "year": year, "rawPersonsThousands": cell["personsThousands"]},
            })
    series_points["national"].sort(key=lambda r: r["referenceDate"])

    for name, j in by_name.items():
        cols = JURISDICTION_TO_MOHFW[name]
        qual, qual_desc = COVERAGE_QUALIFICATIONS[name]
        pts = []
        for mm_dd in ("03-01", "07-01", "10-01"):
            for year in range(2011, 2037):
                cells = [raw_tables[mm_dd][col][year] for col in cols]
                persons_k = sum(c["personsThousands"] for c in cells)
                male_k = sum(c["maleThousands"] for c in cells)
                female_k = sum(c["femaleThousands"] for c in cells)
                pts.append({
                    "jurisdictionId": j["id"],
                    "jurisdictionName": name,
                    "referenceYear": year,
                    "referenceDate": f"{year}-{mm_dd}T00:00:00+05:30",
                    "value": persons_k * 1000,
                    "maleValue": male_k * 1000,
                    "femaleValue": female_k * 1000,
                    "originalValue": persons_k,
                    "originalUnit": "thousands",
                    "coverageQualification": qual,
                    "coverageDescription": qual_desc,
                    "sourceLocator": {
                        "table": cells[0]["table"],
                        "columns": cols,
                        "pdfPages": [c["pdfPage"] for c in cells],
                        "year": year,
                        "rawPersonsThousands": [c["personsThousands"] for c in cells],
                    },
                })
        pts.sort(key=lambda r: r["referenceDate"])
        series_points[name] = pts

    # Optional cross-check against Phase 5 NCRB 2024 normalized file when present locally.
    ncrb_check = {"checked": False}
    ncrb_path = ROOT / ".recovery-local/phase5/normalized/official.json"
    if ncrb_path.exists():
        norm = json.loads(ncrb_path.read_text(encoding="utf-8"))
        max_tot_diff = 0.0
        for row in norm.get("total", {}).get("rows", []):
            jul_2024 = next(p for p in series_points[row["name"]] if p["referenceDate"].startswith("2024-07-01"))
            diff = abs(round(jul_2024["originalValue"] / 100.0, 1) - row["values"][-3])
            if diff > 0.15:
                raise ValueError(f"MoHFW 2024 vs NCRB 2024 discrepancy for {row['name']}: {diff} lakh")
            max_tot_diff = max(max_tot_diff, diff)
        ncrb_check = {"checked": True, "jurisdictionsChecked": len(norm.get("total", {}).get("rows", [])), "maxDiffLakh": round(max_tot_diff, 3)}

    return {
        "seriesId": source_meta["seriesId"],
        "sourceId": source_meta["id"],
        "sourceSha256": source_meta["sha256"],
        "pointsByScope": series_points,
        "reconciliation": reconciliation,
        "ncrb2024Comparison": ncrb_check,
    }


def extract_un_wpp_csv(path, source_meta):
    points = []
    annual_components = []
    year_start = source_meta.get("yearStart", 2011)
    year_end = source_meta.get("yearEnd", 2037)
    with gzip.open(path, "rt", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            if row.get("ISO3_code") != "IND" or row.get("Variant") != source_meta.get("projectionVariant", "Medium"):
                continue
            year = int(float(row["Time"]))
            if not year_start <= year <= year_end:
                continue
            jan_k = float(row["TPopulation1Jan"])
            jul_k = float(row["TPopulation1July"])
            points.append({
                "jurisdictionId": "ci:country:IN",
                "jurisdictionName": "india",
                "referenceYear": year,
                "referenceDate": f"{year}-01-01T00:00:00+00:00",
                "value": int(round(jan_k * 1000)),
                "originalValue": jan_k,
                "originalUnit": "thousands",
                "coverageQualification": "national-aggregate",
                "coverageDescription": "UN WPP 2024 Medium variant India total (1 January)",
                "sourceLocator": {"csv": "WPP2024_Demographic_Indicators_Medium.csv.gz", "ISO3_code": "IND", "LocID": row.get("LocID"), "Time": year, "column": "TPopulation1Jan", "rawValue": row["TPopulation1Jan"]},
            })
            if year <= 2036:
                male_jul_k = float(row["TPopulationMale1July"])
                female_jul_k = float(row["TPopulationFemale1July"])
                points.append({
                    "jurisdictionId": "ci:country:IN",
                    "jurisdictionName": "india",
                    "referenceYear": year,
                    "referenceDate": f"{year}-07-01T00:00:00+00:00",
                    "value": int(round(jul_k * 1000)),
                    "maleValue": int(round(male_jul_k * 1000)),
                    "femaleValue": int(round(female_jul_k * 1000)),
                    "originalValue": jul_k,
                    "originalUnit": "thousands",
                    "coverageQualification": "national-aggregate",
                    "coverageDescription": "UN WPP 2024 Medium variant India total (1 July)",
                    "sourceLocator": {"csv": "WPP2024_Demographic_Indicators_Medium.csv.gz", "ISO3_code": "IND", "LocID": row.get("LocID"), "Time": year, "column": "TPopulation1July", "rawValue": row["TPopulation1July"]},
                })
                annual_components.append({
                    "year": year,
                    "birthsThousands": float(row["Births"]),
                    "deathsThousands": float(row["Deaths"]),
                    "netMigrationsThousands": float(row["NetMigrations"]),
                    "popChangeThousands": float(row["PopChange"]),
                    "popGrowthRatePercent": float(row["PopGrowthRate"]),
                })
    if len(points) < 50:
        raise ValueError("Incomplete UN WPP 2024 India extraction")
    points.sort(key=lambda r: r["referenceDate"])
    annual_components.sort(key=lambda r: r["year"])
    return {
        "seriesId": source_meta["seriesId"],
        "sourceId": source_meta["id"],
        "sourceSha256": source_meta["sha256"],
        "pointsByScope": {"national": points},
        "annualComponents": annual_components,
    }


def extract_all(*, persist=True, entries=None, store=STORE):
    entries = entries if entries is not None else load_local_acquired(store=store)
    store = Path(store)
    by_id = {e["id"]: e for e in entries}
    mohfw = extract_mohfw_pdf(store / f"{by_id['mohfw-ncp-2011-2036']['sha256']}.pdf", by_id["mohfw-ncp-2011-2036"])
    un_wpp = extract_un_wpp_csv(store / f"{by_id['un-wpp-2024-medium-indicators']['sha256']}.csv.gz", by_id["un-wpp-2024-medium-indicators"])
    bundle = {
        "schemaVersion": 1,
        "primaryNationalSeries": "mohfw-ncp-2020",
        "comparisonNationalSeries": "un-wpp-2024-medium",
        "series": {
            "mohfw-ncp-2020": mohfw,
            "un-wpp-2024-medium": un_wpp,
        },
    }
    if persist:
        out_path = ROOT / ".recovery-local/phase7/normalized/demographic.json"
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(bundle, sort_keys=True, indent=2) + "\n", encoding="utf-8")
        write_json(
            ROOT / "phase7/manifests/normalized.json",
            {
                "contentSha256": content_hash(bundle),
                "fileSha256": sha256(out_path),
                "primaryNationalSeries": bundle["primaryNationalSeries"],
                "comparisonNationalSeries": bundle["comparisonNationalSeries"],
                "mohfwScopes": len(mohfw["pointsByScope"]),
                "mohfwPointsPerScope": len(mohfw["pointsByScope"]["national"]),
                "mohfwReconciliation": mohfw["reconciliation"],
                "ncrb2024Comparison": mohfw["ncrb2024Comparison"],
                "unWppIndiaPoints": len(un_wpp["pointsByScope"]["national"]),
                "sources": [{k: e[k] for k in ("id", "seriesId", "url", "publisher", "title", "edition", "publicationDate", "sha256", "bytes", "retrievedAt")} for e in entries],
            },
        )
    return bundle
