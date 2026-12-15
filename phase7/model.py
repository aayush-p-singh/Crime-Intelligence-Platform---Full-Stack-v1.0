"""Deterministic piecewise-linear demographic estimation engine."""
from datetime import datetime, timezone


SECONDS_PER_HOUR = 3600.0
SECONDS_PER_DAY = 86400.0
SECONDS_PER_JULIAN_YEAR = 31557600.0  # 365.25 days


class OutOfCoverageError(ValueError):
    """Raised when an estimation timestamp falls outside verified projection coverage."""


def parse_timestamp(value):
    if isinstance(value, datetime):
        dt = value
    elif isinstance(value, str) and value.strip():
        text = value.strip()
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        dt = datetime.fromisoformat(text)
    else:
        raise ValueError("A valid ISO-8601 timestamp with timezone is required")
    if dt.tzinfo is None:
        raise ValueError("Timestamps must include an explicit timezone offset")
    return dt.astimezone(timezone.utc)


def validate_reference_points(points):
    if not points:
        raise ValueError("No demographic reference points available")
    parsed = []
    for pt in points:
        ts = parse_timestamp(pt["referenceDate"])
        val = pt.get("value")
        if val is None or type(val) not in (int, float) or val < 0:
            raise ValueError("Reference point value must be finite and nonnegative")
        parsed.append((ts, pt))
    parsed.sort(key=lambda item: item[0])
    for i in range(1, len(parsed)):
        if parsed[i][0] <= parsed[i - 1][0]:
            raise ValueError("Reference timestamps must be strictly increasing without duplicates")
    return parsed


def classify_timestamp(target_dt, now_dt, projection_cutoff_dt=None):
    if projection_cutoff_dt is not None and target_dt <= projection_cutoff_dt and target_dt < now_dt:
        return "historical-estimated-population"
    delta = abs((target_dt - now_dt).total_seconds())
    if delta <= 120.0:
        return "estimated-current-population"
    if target_dt < now_dt:
        return "historical-estimated-population"
    return "projected-future-population"


def estimate_population(points, at=None, *, now=None, projection_cutoff=None):
    """Evaluate deterministic piecewise-linear interpolation P(t) = P0 + (P1 - P0) * (t - t0) / (t1 - t0)."""
    ordered = validate_reference_points(points)
    server_now = parse_timestamp(now) if now is not None else datetime.now(timezone.utc)
    target = parse_timestamp(at) if at is not None else server_now
    cutoff = parse_timestamp(projection_cutoff) if projection_cutoff is not None else None

    min_ts, min_pt = ordered[0]
    max_ts, max_pt = ordered[-1]
    if target < min_ts or target > max_ts:
        raise OutOfCoverageError(
            f"Requested timestamp {target.isoformat()} is outside verified coverage "
            f"[{min_pt['referenceDate']} .. {max_pt['referenceDate']}]; unsupported extrapolation refused."
        )

    # Exact endpoint or single-point match
    for idx, (ts, pt) in enumerate(ordered):
        if ts == target:
            if idx + 1 < len(ordered):
                t0_ts, p0_pt = ts, pt
                t1_ts, p1_pt = ordered[idx + 1]
            elif idx > 0:
                t0_ts, p0_pt = ordered[idx - 1]
                t1_ts, p1_pt = ts, pt
            else:
                raise OutOfCoverageError("At least two bounding reference points are required for slope calculation")
            span = (t1_ts - t0_ts).total_seconds()
            p0, p1 = float(p0_pt["value"]), float(p1_pt["value"])
            slope = (p1 - p0) / span
            exact_val = float(pt["value"])
            return _format_estimate(
                exact_val, target, server_now, t0_ts, p0_pt, t1_ts, p1_pt,
                min_pt, max_pt, slope, span, "exact-reference-point",
                classify_timestamp(target, server_now, cutoff),
            )

    # Interior piecewise-linear interval [t0, t1]
    for idx in range(len(ordered) - 1):
        t0_ts, p0_pt = ordered[idx]
        t1_ts, p1_pt = ordered[idx + 1]
        if t0_ts < target < t1_ts:
            span = (t1_ts - t0_ts).total_seconds()
            elapsed = (target - t0_ts).total_seconds()
            p0, p1 = float(p0_pt["value"]), float(p1_pt["value"])
            slope = (p1 - p0) / span
            value = p0 + (p1 - p0) * (elapsed / span)
            return _format_estimate(
                value, target, server_now, t0_ts, p0_pt, t1_ts, p1_pt,
                min_pt, max_pt, slope, span, "interpolated",
                classify_timestamp(target, server_now, cutoff),
            )
    raise OutOfCoverageError("Unable to bracket requested timestamp")


def _format_estimate(
    value, target, server_now, t0_ts, p0_pt, t1_ts, p1_pt,
    min_pt, max_pt, slope, span, interpolation_status, estimate_classification
):
    p0 = float(p0_pt["value"])
    p1 = float(p1_pt["value"])
    annual_pct = (((p1 / p0) ** (SECONDS_PER_JULIAN_YEAR / span)) - 1.0) * 100.0 if p0 > 0 and p1 >= 0 else None
    return {
        "estimatedPopulation": round(value, 4),
        "estimatedPopulationRounded": int(round(value)),
        "estimationTimestamp": target.isoformat(),
        "serverTimestamp": server_now.isoformat(),
        "interpolationStatus": interpolation_status,
        "estimateClassification": estimate_classification,
        "isLiveMeasurement": False,
        "isProjectionEstimate": True,
        "slopePerSecond": slope,
        "netChangePerHour": slope * SECONDS_PER_HOUR,
        "netChangePerDay": slope * SECONDS_PER_DAY,
        "netChangePerYear": slope * SECONDS_PER_JULIAN_YEAR,
        "annualizedGrowthPercent": round(annual_pct, 4) if annual_pct is not None else None,
        "interval": {
            "startDate": p0_pt["referenceDate"],
            "startPopulation": p0_pt["value"],
            "endDate": p1_pt["referenceDate"],
            "endPopulation": p1_pt["value"],
            "elapsedSeconds": round((target - t0_ts).total_seconds(), 3),
            "intervalSeconds": round(span, 3),
        },
        "validityBounds": {
            "validFrom": min_pt["referenceDate"],
            "validUntil": max_pt["referenceDate"],
        },
    }
