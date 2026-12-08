"""Trusted, unchanged legacy classifier; technical compatibility is not scientific validity."""
import threading
import warnings
import math
from api_errors import APIError
from application_config import ROOT
from recovery.assets import BASELINE, sha256

FEATURES = ("Crime_Rate_2022", "Women_Crimes_2022", "Chargesheet_Rate_2022")
MODEL_LIMITATION = "Legacy experimental classification from historical 2020–2022 training assumptions; not validated future risk, predictive accuracy or individual criminality."


class LegacyModel:
    def __init__(self):
        self._model = None
        self._lock = threading.RLock()

    def load(self):
        with self._lock:
            if self._model is None:
                try:
                    import joblib
                    import sklearn
                    from sklearn.exceptions import InconsistentVersionWarning
                    path = ROOT / "crime-intelligence-platform/crime_model.pkl"
                    if sha256(path) != BASELINE["crime_model.pkl"] or sklearn.__version__ != "1.9.0":
                        raise ValueError("Model compatibility mismatch")
                    with warnings.catch_warnings():
                        warnings.filterwarnings("ignore", category=DeprecationWarning, message="Setting the shape on a NumPy array.*")
                        warnings.filterwarnings("error", category=InconsistentVersionWarning)
                        model = joblib.load(path)
                    if tuple(model.feature_names_in_) != FEATURES:
                        raise ValueError("Model feature contract mismatch")
                    self._model = model
                except Exception:
                    raise APIError("MODEL_UNAVAILABLE", "Legacy experimental model unavailable.", 503) from None
            return self._model

    @staticmethod
    def validate_features(features):
        if not isinstance(features, dict) or features.get("referenceYear", 2022) != 2022:
            raise APIError("INVALID_MODEL_INPUT", "Model inputs require the 2022 historical reference year.")
        values = [features.get(key) for key in FEATURES]
        if any(type(v) not in {int, float} or not math.isfinite(v) or v < 0 for v in values):
            raise APIError("INVALID_MODEL_INPUT", "All three finite, nonnegative historical features are required.")
        if values[1] != int(values[1]) or values[2] > 100:
            raise APIError("INVALID_MODEL_INPUT", "Women-crime count must be integral and chargesheet rate must be 0–100 percent.")
        return values

    def predict_features(self, features):
        import pandas as pd
        values = self.validate_features(features)
        model = self.load()
        try:
            frame = pd.DataFrame([values], columns=FEATURES)
            label = str(model.predict(frame)[0])
            probabilities = {str(key): float(value) for key, value in zip(model.classes_, model.predict_proba(frame)[0])}
        except Exception:
            raise APIError("MODEL_INFERENCE_FAILED", "Legacy model inference failed.", 503) from None
        return {"risk": label, "riskLevel": label, "classificationKind": "legacy-experimental",
                "status": "experimental", "referencePeriod": "2020–2022", "referenceYear": 2022,
                "modelProbabilities": probabilities, "modelProbability": probabilities[label],
                "probabilityMeaning": "Classifier probability, not empirically validated predictive accuracy.",
                "riskScore": None, "predictedTotalCrime": None, "limitation": MODEL_LIMITATION,
                "modelSha256": BASELINE["crime_model.pkl"]}

    def predict_state(self, state):
        if state.get("referenceYear") != 2022:
            raise APIError("INVALID_MODEL_INPUT", "State features do not have the model's reference year.")
        return {"name": state["name"], **self.predict_features(dict(zip(FEATURES, [state.get("crimeRate"), state.get("womenCrime"), state.get("chargesheetRate")])))}
