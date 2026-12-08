from services.crime_tools import active_analytics


class ChartService:
    crime_rate = staticmethod(lambda: active_analytics().rankings("crimeRate", 36))
    women_crime = staticmethod(lambda: active_analytics().rankings("womenCrime", 36))
    chargesheet = staticmethod(lambda: active_analytics().rankings("chargesheetRate", 36))

    @staticmethod
    def risk_distribution():
        return {"available": False, "data": [], "reason": "No validated riskLevel property in historical source."}
