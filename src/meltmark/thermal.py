"""Thermal analysis: sample-cup cooling curves recorded as
temperature points over elapsed seconds.

Analysis derives the liquidus arrest as the temperature of the
slowest-cooling segment before the curve falls below it, the mean
cooling rate across the whole curve, and a verdict against the
liquidus window recorded on the sample. Points must be recorded in
strictly increasing elapsed time so the curve stays a curve."""

from itertools import pairwise
from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Rows, Store, utc_now
from meltmark.units import clean_code, date_or_today

_SELECT = (
    "SELECT s.*, h.code AS heat_code FROM curve_samples s LEFT JOIN heats h ON h.id = s.heat_id"
)


def create_sample(
    store: Store,
    actor: str | None,
    code: str,
    sampled_on: str | None = None,
    heat_code: str | None = None,
    alloy_code: str = "",
    cup_kind: str = "plain",
    liquidus_min_c: int = 0,
    liquidus_max_c: int = 2000,
    notes: str = "",
) -> dict[str, Any]:
    """Start recording a cooling curve for a heat or alloy."""
    cleaned = clean_code(code, "sample code")
    if not heat_code and not alloy_code.strip():
        raise ValidationError("a curve sample needs a heat or an alloy")
    cup = specs.check_member(cup_kind, specs.CUP_KINDS, "cup kind")
    if liquidus_min_c > liquidus_max_c:
        raise ValidationError("liquidus minimum is above the liquidus maximum")
    day = date_or_today(sampled_on, "sampled on")
    with store.audited(actor, "create", "curve_sample", cleaned) as entry:
        heat_id = store.resolve_code("heats", heat_code, "heat") if heat_code else None
        entry.detail = f"heat={heat_code or '-'} alloy={alloy_code.strip() or '-'}"
        store.insert_unique(
            "INSERT INTO curve_samples (code, heat_id, alloy_code, cup_kind, sampled_on, "
            "liquidus_min_c, liquidus_max_c, notes, actor, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                cleaned,
                heat_id,
                alloy_code.strip(),
                cup,
                day,
                liquidus_min_c,
                liquidus_max_c,
                notes.strip(),
                entry.actor,
                utc_now(),
            ),
            "curve sample",
            cleaned,
        )
    return get_sample(store, cleaned)


def _decorate(store: Store, rows: Rows) -> Rows:
    store.attach_children(rows, "curve_points", "sample_id", "points", "elapsed_s")
    for row in rows:
        points = row["points"]
        row["point_count"] = len(points)
        if len(points) >= 2:
            span_s = int(points[-1]["elapsed_s"]) - int(points[0]["elapsed_s"])
            drop_c = int(points[0]["temp_c"]) - int(points[-1]["temp_c"])
            row["duration_s"] = span_s
            row["cooling_rate_milli_c_min"] = drop_c * 60_000 // span_s if span_s else 0
        else:
            row["duration_s"] = 0
            row["cooling_rate_milli_c_min"] = None
    return rows


def get_sample(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(_SELECT + " WHERE s.code = ?", code, "curve sample", "sample code")
    return _decorate(store, [row])[0]


def list_samples(store: Store, heat_code: str | None = None, status: str | None = None) -> Rows:
    rows = store.filtered(
        _SELECT,
        [
            ("h.code = ?", heat_code.strip() if heat_code else None),
            specs.member_filter("s.status = ?", status, specs.CURVE_SAMPLE_STATUSES, "status"),
        ],
        "s.sampled_on DESC, s.code",
    )
    return _decorate(store, rows)


def record_point(
    store: Store,
    actor: str | None,
    code: str,
    sample_code: str,
    elapsed_s: int,
    temp_c: int,
) -> dict[str, Any]:
    """Append one temperature point; elapsed time must increase."""
    cleaned = clean_code(code, "point code")
    if elapsed_s < 0:
        raise ValidationError(f"elapsed seconds must not be negative, got {elapsed_s}")
    if not 0 <= temp_c <= 2000:
        raise ValidationError(f"temperature must be 0..2000 C, got {temp_c}")
    with store.audited(actor, "record_point", "curve_sample", sample_code) as entry:
        sample = get_sample(store, sample_code)
        entry.code = sample["code"]
        if sample["status"] != "recording":
            raise ConflictError(f"sample {sample['code']} is {sample['status']}; points are closed")
        if sample["points"] and elapsed_s <= int(sample["points"][-1]["elapsed_s"]):
            raise ValidationError(
                f"elapsed {elapsed_s}s does not advance past {sample['points'][-1]['elapsed_s']}s"
            )
        entry.detail = f"elapsed_s={elapsed_s} temp_c={temp_c}"
        store.insert_unique(
            "INSERT INTO curve_points (code, sample_id, elapsed_s, temp_c, actor, "
            "created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (cleaned, sample["id"], elapsed_s, temp_c, entry.actor, utc_now()),
            "curve point",
            cleaned,
        )
    return get_sample(store, sample_code)


def _liquidus_arrest(points: Rows) -> int:
    """Temperature where cooling slowest: the segment with the least
    drop per second, stated at the segment start. Exact fractions
    compare by cross-multiplication, never floats."""
    best_temp = int(points[0]["temp_c"])
    best_drop: int | None = None
    best_span = 1
    for earlier, later in pairwise(points):
        span = int(later["elapsed_s"]) - int(earlier["elapsed_s"])
        drop = int(earlier["temp_c"]) - int(later["temp_c"])
        if best_drop is None or drop * best_span < best_drop * span:
            best_drop, best_span = drop, span
            best_temp = int(earlier["temp_c"])
    return best_temp


def analyse_sample(store: Store, actor: str | None, code: str) -> dict[str, Any]:
    """Close a recording sample, deriving liquidus and window verdict
    from its recorded points."""
    with store.audited(actor, "analyse", "curve_sample", code) as entry:
        sample = get_sample(store, code)
        entry.code = sample["code"]
        if sample["status"] != "recording":
            raise ConflictError(
                f"sample {sample['code']} is {sample['status']}; only recording analyses"
            )
        if len(sample["points"]) < 3:
            raise ConflictError(
                f"sample {sample['code']} has {len(sample['points'])} points; "
                "analysis needs at least 3"
            )
        liquidus = _liquidus_arrest(sample["points"])
        if liquidus < int(sample["liquidus_min_c"]):
            verdict = "below_window"
        elif liquidus > int(sample["liquidus_max_c"]):
            verdict = "above_window"
        else:
            verdict = "in_window"
        entry.detail = f"liquidus_c={liquidus} verdict={verdict}"
        store.conn.execute(
            "UPDATE curve_samples SET status = 'analysed', liquidus_c = ?, "
            "verdict = ? WHERE id = ?",
            (liquidus, verdict, sample["id"]),
        )
    return get_sample(store, code)


def thermal_report(store: Store) -> dict[str, Any]:
    """Analysed samples by verdict and mean liquidus by alloy."""
    totals = store.aggregate(
        "SELECT COUNT(*) AS samples, SUM(status = 'analysed') AS analysed, "
        "SUM(verdict = 'in_window') AS in_window FROM curve_samples"
    )
    analysed = int(totals["analysed"] or 0)
    in_window = int(totals["in_window"] or 0)
    by_alloy = store.rows(
        "SELECT alloy_code, COUNT(*) AS samples, "
        "CAST(AVG(liquidus_c) AS INTEGER) AS avg_liquidus_c "
        "FROM curve_samples WHERE status = 'analysed' AND alloy_code != '' "
        "GROUP BY alloy_code ORDER BY alloy_code"
    )
    return {
        "samples": int(totals["samples"]),
        "analysed": analysed,
        "in_window": in_window,
        "in_window_bp": in_window * 10_000 // analysed if analysed else 0,
        "by_alloy": by_alloy,
    }
