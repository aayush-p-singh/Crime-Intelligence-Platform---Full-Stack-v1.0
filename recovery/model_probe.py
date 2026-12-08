"""Only the owner-approved SHA-256 artifact is allowed; no AI providers or dotenv."""
import hashlib
import json
import os
from pathlib import Path
import socket
import sys
import warnings

EXPECTED = "f9c9e3022b88f48fe3be365e20f050b1302132ab6d4510d365c99b3d3c594865"
path = Path(__file__).resolve().parents[1] / "crime-intelligence-platform" / "crime_model.pkl"
if hashlib.sha256(path.read_bytes()).hexdigest() != EXPECTED:
    raise SystemExit("Trusted original model checksum mismatch")
system_environment = {k: v for k, v in os.environ.items()
                      if k.upper() in {"SYSTEMROOT", "WINDIR", "TEMP", "TMP", "SYSTEMDRIVE"}}
os.environ.clear()
os.environ.update(system_environment)


def reject_network(*args, **kwargs):
    raise RuntimeError("Network disabled for isolated trusted model probe")


socket.socket.connect = reject_network
socket.socket.connect_ex = reject_network
socket.create_connection = reject_network
import joblib
import pandas as pd
import sklearn

from sklearn.exceptions import InconsistentVersionWarning
warnings.simplefilter("error", InconsistentVersionWarning)
with warnings.catch_warnings(record=True) as load_warnings:
    warnings.simplefilter("always", DeprecationWarning)
    model = joblib.load(path)
features = ["Crime_Rate_2022", "Women_Crimes_2022", "Chargesheet_Rate_2022"]
if list(model.feature_names_in_) != features or sklearn.__version__ != "1.9.0":
    raise SystemExit("Model/environment compatibility mismatch")
examples = pd.DataFrame([[368.2, 25503, 88.9], [1518.2, 14247, 34.1], [71.8, 49, 71.7]], columns=features)
predictions = model.predict(examples)
probabilities = model.predict_proba(examples)
print(json.dumps({"trusted_original_sha256": EXPECTED, "python": sys.version.split()[0],
                  "scikit_learn": sklearn.__version__, "model_class": type(model).__name__,
                  "feature_names": features, "classes": model.classes_.tolist(),
                  "sample_jurisdictions": ["andhra pradesh", "delhi", "nagaland"],
                  "predictions": predictions.tolist(), "probabilities": probabilities.tolist(),
                  "load_warnings": sorted({str(w.message) for w in load_warnings}),
                  "network_calls_permitted": False, "retrained": False}, indent=2))
