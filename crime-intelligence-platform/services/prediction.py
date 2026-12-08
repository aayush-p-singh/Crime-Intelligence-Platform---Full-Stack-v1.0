from services.crime_tools import active_analytics
from services.legacy_model import LegacyModel


class PredictionService:
    def __init__(self):
        self.model = LegacyModel()

    def predict_state(self, state):
        return self.model.predict_state(active_analytics().state(state))


prediction_service = PredictionService()
