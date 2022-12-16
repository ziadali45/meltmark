"""SPC points and statistics: exact Decimal mean, sample sigma, Cp/Cpk,
and out-of-control rules over a series' points in measured order."""

from decimal import Decimal
from itertools import pairwise
from typing import Any

from meltmark import spc
from meltmark.errors import ConflictError
from meltmark.store import Store, utc_now
from meltmark.units import clean_code, parse_moment

# Capability and sigma are reported to four decimal places; the stored
# points stay exact integers so recomputation never drifts.
_QUANT = Decimal("0.0001")


def record_point(
    store: Store,
    actor: str | None,
    code: str,
    series_code: str,
    value_milli: int,
    measured_at: str,
    source_ref: str = "",
) -> dict[str, Any]:
    code = clean_code(code, "SPC point code")
    moment = parse_moment(measured_at, "measured at")
    with store.audited(actor, "record_point", "spc_series", series_code) as entry:
        series = spc.get_series(store, series_code)
        entry.code = series["code"]
        entry.detail = f"{code}={value_milli}"
        if series["status"] == "retired":
            raise ConflictError(f"SPC series {series['code']} is retired")
        store.insert_unique(
            "INSERT INTO spc_points (code, series_id, value_milli, measured_at, "
            "source_ref, actor, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                code,
                series["id"],
                value_milli,
                moment.isoformat(),
                source_ref.strip(),
                entry.actor,
                utc_now(),
            ),
            "SPC point",
            code,
        )
    return series_statistics(store, series_code)


def list_points(store: Store, series_code: str) -> list[dict[str, Any]]:
    series = spc.get_series(store, series_code)
    return store.rows(
        "SELECT code, value_milli, measured_at, source_ref, actor "
        "FROM spc_points WHERE series_id = ? ORDER BY measured_at, id",
        (series["id"],),
    )


def _mean_sigma(values: list[int]) -> tuple[Decimal, Decimal]:
    count = Decimal(len(values))
    mean = sum((Decimal(value) for value in values), Decimal(0)) / count
    if len(values) < 2:
        return mean, Decimal(0)
    variance = sum(((Decimal(value) - mean) ** 2 for value in values), Decimal(0)) / (count - 1)
    return mean, variance.sqrt()


def _capability(series: dict[str, Any], mean: Decimal, sigma: Decimal) -> dict[str, Any]:
    result: dict[str, Any] = {"cp": None, "cpk": None, "cpu": None, "cpl": None}
    if sigma == 0:
        return result
    lsl = series["lsl_milli"]
    usl = series["usl_milli"]
    if lsl is not None:
        result["cpl"] = str(((mean - Decimal(lsl)) / (3 * sigma)).quantize(_QUANT))
    if usl is not None:
        result["cpu"] = str(((Decimal(usl) - mean) / (3 * sigma)).quantize(_QUANT))
    if lsl is not None and usl is not None:
        result["cp"] = str(((Decimal(usl) - Decimal(lsl)) / (6 * sigma)).quantize(_QUANT))
        result["cpk"] = min(result["cpu"], result["cpl"], key=Decimal)
    elif result["cpu"] is not None:
        result["cpk"] = result["cpu"]
    elif result["cpl"] is not None:
        result["cpk"] = result["cpl"]
    return result


def series_statistics(store: Store, series_code: str) -> dict[str, Any]:
    """Mean, sigma, range, spec conformance and capability for a series.
    With fewer than two points sigma is zero and capability is reported
    as null rather than invented."""
    series = spc.get_series(store, series_code)
    points = list_points(store, series_code)
    values = [int(point["value_milli"]) for point in points]
    result: dict[str, Any] = {
        "series_code": series["code"],
        "kind": series["kind"],
        "unit": series["unit"],
        "alloy_code": series["alloy_code"],
        "part_number": series["part_number"],
        "points": len(values),
        "lsl_milli": series["lsl_milli"],
        "usl_milli": series["usl_milli"],
        "target_milli": series["target_milli"],
    }
    if not values:
        result.update(
            {
                "mean_milli": None,
                "sigma_milli": None,
                "min_milli": None,
                "max_milli": None,
                "out_of_spec": 0,
                "cp": None,
                "cpk": None,
            }
        )
        return result
    mean, sigma = _mean_sigma(values)
    ordered = sorted(values)
    middle = len(ordered) // 2
    if len(ordered) % 2:
        median = Decimal(ordered[middle])
    else:
        median = (Decimal(ordered[middle - 1]) + Decimal(ordered[middle])) / 2
    result["median_milli"] = str(median.quantize(_QUANT))
    lsl = series["lsl_milli"]
    usl = series["usl_milli"]
    out_of_spec = sum(
        1
        for value in values
        if (lsl is not None and value < lsl) or (usl is not None and value > usl)
    )
    result.update(
        {
            "mean_milli": str(mean.quantize(_QUANT)),
            "sigma_milli": str(sigma.quantize(_QUANT)),
            "min_milli": min(values),
            "max_milli": max(values),
            "out_of_spec": out_of_spec,
            "out_of_spec_bp": out_of_spec * 10_000 // len(values),
        }
    )
    result.update(_capability(series, mean, sigma))
    return result


def _rule_violations(values: list[int], mean: Decimal, sigma: Decimal) -> list[dict[str, Any]]:
    """Western-Electric style rules over points in measured order. Each
    violation names the rule and the point index where it completed, so
    the chart reader can find the exact point that tripped it."""
    violations: list[dict[str, Any]] = []
    if sigma == 0 or len(values) < 2:
        return violations
    zscores = [(Decimal(value) - mean) / sigma for value in values]
    for index, zscore in enumerate(zscores):
        if abs(zscore) > 3:
            violations.append(
                {"rule": "beyond_3sigma", "point_index": index, "value_milli": values[index]}
            )
    for end in range(7, len(values)):
        window = zscores[end - 7 : end + 1]
        if all(z > 0 for z in window) or all(z < 0 for z in window):
            violations.append({"rule": "run_8", "point_index": end, "value_milli": values[end]})
    for end in range(5, len(values)):
        window_values = values[end - 5 : end + 1]
        rising = all(later > earlier for earlier, later in pairwise(window_values))
        falling = all(later < earlier for earlier, later in pairwise(window_values))
        if rising or falling:
            violations.append({"rule": "trend_6", "point_index": end, "value_milli": values[end]})
    for end in range(2, len(values)):
        window_z = zscores[end - 2 : end + 1]
        above = sum(1 for z in window_z if z > 2)
        below = sum(1 for z in window_z if z < -2)
        if above >= 2 or below >= 2:
            violations.append(
                {
                    "rule": "two_of_three_2sigma",
                    "point_index": end,
                    "value_milli": values[end],
                }
            )
    violations.sort(key=lambda row: (row["point_index"], row["rule"]))
    return violations


def control_chart(store: Store, series_code: str) -> dict[str, Any]:
    """Statistics plus control limits (mean +/- 3 sigma) and every
    out-of-control rule violation in measured order."""
    series = spc.get_series(store, series_code)
    points = list_points(store, series_code)
    values = [int(point["value_milli"]) for point in points]
    stats = series_statistics(store, series_code)
    if values:
        mean, sigma = _mean_sigma(values)
        stats["ucl_milli"] = str((mean + 3 * sigma).quantize(_QUANT))
        stats["lcl_milli"] = str((mean - 3 * sigma).quantize(_QUANT))
        stats["violations"] = _rule_violations(values, mean, sigma)
    else:
        stats["ucl_milli"] = None
        stats["lcl_milli"] = None
        stats["violations"] = []
    stats["in_control"] = not stats["violations"]
    stats["series_status"] = series["status"]
    return stats


def capability_report(
    store: Store, alloy_code: str | None = None, part_number: str | None = None
) -> dict[str, Any]:
    """Capability for every series matching an alloy and/or part, worst
    Cpk first so the least capable characteristic leads the report.
    Series without enough points report null Cpk and sort last."""
    matching = spc.list_series(store, alloy_code=alloy_code, part_number=part_number)
    rows = [series_statistics(store, row["code"]) for row in matching]

    def sort_key(row: dict[str, Any]) -> tuple[int, Decimal, str]:
        cpk = row.get("cpk")
        if cpk is None:
            return (1, Decimal(0), row["series_code"])
        return (0, Decimal(cpk), row["series_code"])

    rows.sort(key=sort_key)
    capable = sum(
        1 for row in rows if row.get("cpk") is not None and Decimal(row["cpk"]) >= Decimal("1.33")
    )
    return {
        "alloy_code": alloy_code.strip().upper() if alloy_code else None,
        "part_number": part_number.strip() if part_number else None,
        "series": rows,
        "series_count": len(rows),
        "capable_count": capable,
    }
