"""Tests for deterministic piecewise-linear population estimation methodology."""
import pytest

from phase7.model import OutOfCoverageError, estimate_population


SAMPLE_POINTS = [
    {"referenceDate": "2024-01-01T00:00:00+00:00", "value": 1000000},
    {"referenceDate": "2024-07-01T00:00:00+00:00", "value": 1009100},  # 182 days in 2024 (leap year) -> +50/day
    {"referenceDate": "2025-01-01T00:00:00+00:00", "value": 1009100},  # zero growth segment
    {"referenceDate": "2026-01-01T00:00:00+00:00", "value": 1005450},  # negative growth segment (-10/day)
]


def test_exact_endpoints_and_midpoint():
    e0 = estimate_population(SAMPLE_POINTS, at="2024-01-01T00:00:00+00:00", now="2024-06-01T00:00:00+00:00")
    assert e0["estimatedPopulationRounded"] == 1000000
    assert e0["interpolationStatus"] == "exact-reference-point"

    e_end = estimate_population(SAMPLE_POINTS, at="2026-01-01T00:00:00+00:00", now="2024-06-01T00:00:00+00:00")
    assert e_end["estimatedPopulationRounded"] == 1005450
    assert e_end["estimateClassification"] == "projected-future-population"

    # Leap year 2024: Jan 1 -> Jul 1 is 182 days; midpoint is +91 days (April 1)
    mid = estimate_population(SAMPLE_POINTS, at="2024-04-01T00:00:00+00:00", now="2024-06-01T00:00:00+00:00")
    assert mid["estimatedPopulationRounded"] == 1004550
    assert mid["interpolationStatus"] == "interpolated"
    assert mid["netChangePerDay"] == pytest.approx(50.0, rel=1e-6)


def test_timezone_equivalence_and_determinism():
    a = estimate_population(SAMPLE_POINTS, at="2024-03-15T12:00:00+00:00", now="2024-03-15T12:00:00+00:00")
    b = estimate_population(SAMPLE_POINTS, at="2024-03-15T17:30:00+05:30", now="2024-03-15T17:30:00+05:30")
    assert a["estimatedPopulation"] == b["estimatedPopulation"]
    assert a["slopePerSecond"] == b["slopePerSecond"]
    assert a["estimateClassification"] == "estimated-current-population"
    assert a["isLiveMeasurement"] is False and a["isProjectionEstimate"] is True

    with pytest.raises(ValueError):
        estimate_population(SAMPLE_POINTS, at="2024-03-15T12:00:00")  # naive timestamp rejected


def test_zero_and_negative_growth_and_continuity():
    zero = estimate_population(SAMPLE_POINTS, at="2024-10-01T00:00:00+00:00", now="2024-06-01T00:00:00+00:00")
    assert zero["estimatedPopulationRounded"] == 1009100
    assert zero["netChangePerDay"] == 0.0
    assert zero["slopePerSecond"] == 0.0

    neg = estimate_population(SAMPLE_POINTS, at="2025-07-02T12:00:00+00:00", now="2024-06-01T00:00:00+00:00")
    assert neg["netChangePerDay"] == pytest.approx(-10.0, rel=1e-6)
    assert neg["estimatedPopulation"] < 1009100


def test_out_of_coverage_refuses_extrapolation():
    with pytest.raises(OutOfCoverageError):
        estimate_population(SAMPLE_POINTS, at="2023-12-31T23:59:59+00:00")
    with pytest.raises(OutOfCoverageError):
        estimate_population(SAMPLE_POINTS, at="2026-01-01T00:00:01+00:00")
    with pytest.raises(ValueError):
        estimate_population([SAMPLE_POINTS[0]], at="2024-01-01T00:00:00+00:00")
