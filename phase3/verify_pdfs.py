"""Compare actual browser downloads with the real isolated historical API."""
import json
from pathlib import Path
import requests
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]


def main():
    results = []
    for name, scope in (("national", None), ("delhi", "delhi"), ("comparison", "delhi|bihar")):
        response = requests.get("http://127.0.0.1:5001/api/report", params={"states": scope} if scope else {}, timeout=10)
        response.raise_for_status()
        packet = response.json()
        path = ROOT / f".recovery-local/phase3-evidence/{name}.pdf"
        pdf = PdfReader(path)
        text = "\n".join(page.extract_text() for page in pdf.pages)
        assert "Historical Intelligence Briefing" in text and "2020-2022" in text
        assert f"2022 registered crimes: {packet['metrics']['totalCrime']:,}" in text
        assert f"2022 reported crimes against women: {packet['metrics']['totalWomenCrime']:,}" in text
        for history in packet["metrics"]["history"]:
            assert f"{history['name']}: {history['value']:,} registered crimes" in text
        for state in packet["states"]:
            assert state["name"].upper() in text
            assert f"2022 registered crimes: {state['totalCrime']:,}; women-crime cases: {state['womenCrime']:,}" in text
        assert "not independent certification" in text and "not all actual crime incidence" in text
        assert "No live crime intelligence" in text and "none are invented" in text
        results.append({"scope":name,"pages":len(pdf.pages),"bytes":path.stat().st_size,"matchedDatabaseCounts":True,"matchedAllStateRows":True,"limitationsPresent":True})
    (ROOT/"phase3/evidence/pdf-tests.json").write_text(json.dumps({"results":results,"visualReview":"See rendered page evidence; inspect before delivery."},indent=2)+"\n",encoding="utf-8")
    print("3 browser-generated PDFs match API historical counts, annual totals and all jurisdiction rows")


if __name__ == "__main__": main()
