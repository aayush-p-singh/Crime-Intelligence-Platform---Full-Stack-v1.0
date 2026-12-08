import copy
import json
import os
from pathlib import Path

import pytest
from recovery.assets import ARTIFACTS, write_json
from recovery.data import build_bundle
from recovery.graph import connect, expected_records, inspect_tx, read_config, run_loader, verify_database, verify_identity


@pytest.fixture
def target():
    path = os.getenv("CRIME_INTEL_RECOVERY_TEST_CONFIG")
    if not path:
        pytest.skip("Explicit isolated test config not supplied")
    config = read_config(path)
    if config["role"] != "test":
        pytest.fail("Integration tests require the separate test instance")
    return Path(path), config


def snapshot(config):
    with connect(config) as driver, driver.session(database=config["database"]) as session:
        verify_identity(session, config)
        return session.execute_read(inspect_tx, expected_records(build_bundle()[0]), allow_empty=True)


def test_transaction_rollback(target):
    path, config = target
    before = snapshot(config)

    def fail_after_write(tx):
        raise RuntimeError("Deliberate integration rollback")

    with pytest.raises(RuntimeError, match="Deliberate integration rollback"):
        run_loader(ARTIFACTS / "historical-recovery.json", path, apply=True, _after_write=fail_after_write)
    assert snapshot(config) == before


def test_apply_idempotency_and_constraint(target):
    path, config = target
    first = run_loader(ARTIFACTS / "historical-recovery.json", path, apply=True)
    second = run_loader(ARTIFACTS / "historical-recovery.json", path, apply=True)
    assert first["after"] == second["after"] == second["before"]
    assert second["after"]["nodes"] == 36 and second["after"]["relationships"] == 0
    assert verify_database(ARTIFACTS / "historical-recovery.json", path)["constraint_verified"]
    from neo4j.exceptions import ConstraintError
    with connect(config) as driver, driver.session(database=config["database"]) as session:
        with pytest.raises(ConstraintError):
            session.execute_write(lambda tx: tx.run("CREATE (:State {name: $name})", name="delhi").consume())
    assert snapshot(config) == second["after"]


def test_dry_run_and_invalid_input_preserve_database(target, tmp_path):
    path, config = target
    before = snapshot(config)
    assert run_loader(ARTIFACTS / "historical-recovery.json", path)["writes"] is False
    changed = copy.deepcopy(build_bundle()[0])
    changed["records"][0]["crime2022"] = -1
    invalid = tmp_path / "invalid.json"
    write_json(invalid, changed)
    with pytest.raises(ValueError):
        run_loader(invalid, path, apply=True)
    assert snapshot(config) == before


def test_conflicting_data_detected_and_rolled_back(target):
    _, config = target
    before = snapshot(config)
    with connect(config) as driver, driver.session(database=config["database"]) as session:
        def conflict(tx):
            tx.run("CREATE (:Phase2ConflictProbe {probe: $probe})", probe="rollback-only").consume()
            inspect_tx(tx, expected_records(build_bundle()[0]))
        with pytest.raises(ValueError, match="Unexpected nodes"):
            session.execute_write(conflict)
    assert snapshot(config) == before


def test_numeric_type_conflict_rejected_and_rolled_back(target):
    _, config = target
    before = snapshot(config)
    with connect(config) as driver, driver.session(database=config["database"]) as session:
        def conflict(tx):
            tx.run("MATCH (s:State {name: $name}) SET s.crime2022 = toFloat(s.crime2022)", name="delhi").consume()
            inspect_tx(tx, expected_records(build_bundle()[0]))
        with pytest.raises(ValueError, match="numeric property type"):
            session.execute_write(conflict)
    assert snapshot(config) == before
