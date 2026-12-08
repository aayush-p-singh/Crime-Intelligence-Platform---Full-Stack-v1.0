"""Legacy adapters delegate to the application's single analytical layer."""
from flask import current_app, has_app_context
from graph.neo4j_connection import Neo4jConnection
from services.analytics import AnalyticsService

_database = Neo4jConnection()
_analytics = AnalyticsService(_database)


def active_analytics():
    return current_app.extensions["analytics"] if has_app_context() else _analytics


class CrimeTools:
    get_state = staticmethod(lambda state: active_analytics().state(state))
    get_state_data = get_state
    compare_states = staticmethod(lambda first, second: active_analytics().comparison(first, second))
    get_dashboard_kpis = staticmethod(lambda: active_analytics().national())
    get_top_states = staticmethod(lambda metric, limit=5: active_analytics().rankings(metric, limit))
