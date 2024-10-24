"""Thermal analysis: sample-cup cooling curves recorded as
temperature points over elapsed seconds.

Analysis derives the liquidus arrest as the temperature of the
slowest-cooling segment before the curve falls below it, the mean
cooling rate across the whole curve, and a verdict against the
liquidus window recorded on the sample. Points must be recorded in
strictly increasing elapsed time so the curve stays a curve."""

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
