"""Historical compatibility responses; no synthetic threat scores or provider calls."""
from datetime import datetime, timezone
from api_errors import APIError

CATEGORY_KEYS = ("overallThreat", "cybercrime", "womenSafety", "financialFraud", "organizedCrime", "propertyCrime", "violentCrime", "emergingCrimes")


class ThreatIntelligenceService:
    def __init__(self, analytics=None, model=None):
        self.analytics, self.model = analytics, model

    def _services(self):
        if self.analytics is None or self.model is None:
            from flask import current_app
            return current_app.extensions["analytics"], current_app.extensions["legacy_model"]
        return self.analytics, self.model

    def assessment(self, state):
        _, model = self._services()
        try:
            prediction = model.predict_state(state)
        except APIError as error:
            prediction = {"risk": None, "riskLevel": None, "status": "unavailable", "limitation": error.message}
        return {"name": state["name"], "riskLevel": None, "threatScore": None, "confidence": "Unavailable", "lastUpdated": datetime.now(timezone.utc).isoformat(),
            "historicalStatistics": state, "prediction": prediction, "recentIntelligence": "Current intelligence unavailable.",
            "cyberActivity": "Category unavailable.", "financialFraudActivity": "Category unavailable.", "emergingThreats": [],
            "executiveSummary": f"Annual {state['referenceYear']} descriptive evidence; no validated current threat assessment.", "threatAssessment": "Unsupported by current historical source.",
            "policeRecommendations": [], "citizenRecommendations": [], "recentHeadlines": [], "supportingSources": [],
            "categoryScores": {key: None for key in CATEGORY_KEYS}}

    def get_overview(self):
        analytics, _ = self._services()
        return [self.assessment(state) for state in analytics.states()]

    def get_state(self, state_name):
        analytics, _ = self._services()
        return self.assessment(analytics.state(state_name))
