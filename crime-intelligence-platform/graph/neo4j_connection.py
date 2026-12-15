"""One lazy, fork-aware, read-only application pool with an explicit database."""
import atexit
import os
import threading
from neo4j import GraphDatabase, READ_ACCESS, unit_of_work
from application_config import ApplicationConfig
from api_errors import APIError, DatabaseUnavailable


class Neo4jConnection:
    def __init__(self, config=None):
        self.config = config
        self._driver = None
        self._pid = None
        self._lock = threading.RLock()
        self._target = None
        atexit.register(self.close)

    @property
    def driver(self):
        with self._lock:
            if self._driver is not None and self._pid != os.getpid():
                self._driver = None
            if self._driver is None:
                try:
                    config = self.config or ApplicationConfig.from_env()
                    target = config.database_target()
                    driver = GraphDatabase.driver(target["uri"], auth=(target["username"], target["password"]),
                        connection_timeout=config.connection_timeout, connection_acquisition_timeout=5,
                        max_transaction_retry_time=3, max_connection_pool_size=4, max_connection_lifetime=200)
                    try:
                        driver.verify_connectivity()
                        from recovery.graph import verify_identity
                        with driver.session(database=target["database"], default_access_mode=READ_ACCESS) as session:
                            verify_identity(session, target)
                    except Exception:
                        driver.close()
                        raise
                    self._driver, self._pid, self._target = driver, os.getpid(), target
                except Exception:
                    raise DatabaseUnavailable() from None
            return self._driver

    def run_query(self, query, **params):
        if query not in READ_QUERIES:
            raise APIError("READ_ONLY_QUERY_REQUIRED", "Unsupported analytical query.")
        try:
            driver = self.driver
            timeout = (self.config or ApplicationConfig.from_env()).query_timeout
            @unit_of_work(timeout=timeout)
            def read(tx):
                return [dict(record) for record in tx.run(query, **params)]
            with driver.session(database=self._target["database"], default_access_mode=READ_ACCESS) as session:
                return session.execute_read(read)
        except APIError:
            raise
        except Exception:
            self.close()
            raise DatabaseUnavailable() from None

    def get_state_data(self, state_name):
        from services.analytics import AnalyticsService
        return AnalyticsService(self).state(state_name)

    def close(self):
        with self._lock:
            if self._driver is not None:
                self._driver.close()
                self._driver = None


STATES_QUERY = "MATCH (s:State) RETURN properties(s) AS state ORDER BY s.name"
RELATIONSHIPS_QUERY = "MATCH ()-[r]->() RETURN count(r) AS count"
from phase4.queries import READ_QUERIES as TEMPORAL_READ_QUERIES
from phase5.reader import OFFICIAL_MARKER
from phase6.pagination import READ_QUERIES as PAGINATED_READ_QUERIES
from phase7.queries import DEMOGRAPHIC_READ_QUERIES
READ_QUERIES = frozenset({STATES_QUERY, RELATIONSHIPS_QUERY, OFFICIAL_MARKER}) | TEMPORAL_READ_QUERIES | PAGINATED_READ_QUERIES | DEMOGRAPHIC_READ_QUERIES
