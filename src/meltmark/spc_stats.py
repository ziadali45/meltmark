"""SPC points and statistics: exact Decimal mean, sample sigma, Cp/Cpk,
and out-of-control rules over a series' points in measured order."""

from decimal import Decimal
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
