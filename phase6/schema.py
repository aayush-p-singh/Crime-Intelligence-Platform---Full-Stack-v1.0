"""Additional seek indexes; existing Community constraints and graph data remain intact."""
from recovery.graph import read_config, connect, verify_identity


def ensure(config_path):
    config=read_config(config_path)
    with connect(config) as driver,driver.session(database='neo4j') as session:
        verify_identity(session,config)
        for label in ('CrimeObservation','PopulationObservation'):
            session.run(f'CREATE INDEX ci6_{label.lower()}_snapshot_cursor IF NOT EXISTS FOR (o:{label}) ON (o.revisionId,o.id)').consume()
        session.run('CALL db.awaitIndexes(30)').consume()
        return {'snapshotCursorIndexes':2,'online':True}
