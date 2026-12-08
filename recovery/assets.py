"""Immutable owner-controlled input baseline recorded during Phase 1."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "crime-intelligence-platform"
ARTIFACTS = ROOT / "recovery" / "artifacts"
DATASET_ID = "crime-intel-historical-2020-2022-v1"
BASELINE_HEAD = "42804a128e70de92db66e8ddbcce6430c9c17384"
BASELINE = {
    "data/ipc_sll_statewise.csv": "9f8ae7eb89899e2f4732f59475819bc57f17bb40442c8a93c29897ac792fae25",
    "data/women_crime_statewise.csv": "79e6785af1780acf9e38dd5da3a88476658315fc8f4fde96773b6e06c92809ba",
    "data/processed/final_project_dataset.csv": "2d48a299316ad49587f3136d6b5e628a58a266090440823c7ba5d8e1d1d2a967",
    "data/population_census_2011.xlsx": "7a8f70d46c43b5dd30eefe920f251752f69f6af8589594c21ac06499074646f5",
    "crime_model.pkl": "f9c9e3022b88f48fe3be365e20f050b1302132ab6d4510d365c99b3d3c594865",
    "crime_data_analysis_final.ipynb": "ebadbc93c5df351e4b928fd92e880604e743219abd92dde63c12b903a3906381",
}


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":"))


def content_hash(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def verify_originals():
    actual = {name: sha256(BACKEND / name) for name in BASELINE}
    if actual != BASELINE:
        raise ValueError("Protected original asset checksum mismatch; recovery stopped")
    return actual


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")
