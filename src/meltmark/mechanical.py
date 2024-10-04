"""Mechanical test batches: tensile, impact, hardness, bend and
fatigue specimens grouped by heat or part, judged against the minima
recorded with each specimen.

A specimen verdict is derived when it is recorded: any measured value
below its stated minimum fails it, and a specimen with no measured
value at all is refused rather than passed by default. Completing a
batch derives its result from specimen verdicts, so a batch cannot
pass over a failed specimen."""

from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError, NotFoundError, ValidationError
from meltmark.store import Rows, Store, utc_now
from meltmark.units import clean_code, date_or_today, require_non_negative

_SELECT = (
    "SELECT b.*, h.code AS heat_code FROM mech_test_batches b LEFT JOIN heats h ON h.id = b.heat_id"
)


def create_batch(
    store: Store,
    actor: str | None,
    code: str,
    tested_on: str | None = None,
    heat_code: str | None = None,
    part_number: str = "",
    alloy_code: str = "",
    standard: str = "",
    lab: str = "",
    notes: str = "",
) -> dict[str, Any]:
    """Open a mechanical test batch for a heat, a part, or both."""
    cleaned = clean_code(code, "batch code")
    if not heat_code and not part_number.strip():
        raise ValidationError("a test batch needs a heat or a part number")
    day = date_or_today(tested_on, "tested on")
    with store.audited(actor, "create", "mech_test_batch", cleaned) as entry:
        heat_id = None
        if heat_code:
            heat = store.one("SELECT id FROM heats WHERE code = ?", (heat_code.strip(),))
            if heat is None:
                raise NotFoundError(f"heat not found: {heat_code}")
            heat_id = int(heat["id"])
        entry.detail = f"heat={heat_code or '-'} part={part_number.strip() or '-'}"
        store.insert_unique(
            "INSERT INTO mech_test_batches (code, heat_id, part_number, alloy_code, "
            "standard, lab, tested_on, notes, actor, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                cleaned,
                heat_id,
                part_number.strip(),
                alloy_code.strip(),
                standard.strip(),
                lab.strip(),
                day,
                notes.strip(),
                entry.actor,
                utc_now(),
            ),
            "mech test batch",
            cleaned,
        )
    return get_batch(store, cleaned)


def _decorate(store: Store, rows: Rows) -> Rows:
    store.attach_children(rows, "mech_specimens", "batch_id", "specimens", "code")
    for row in rows:
        row["specimen_count"] = len(row["specimens"])
        row["failed_count"] = sum(1 for item in row["specimens"] if item["verdict"] == "fail")
        tensile = [int(item["tensile_mpa"]) for item in row["specimens"] if item["tensile_mpa"]]
        row["min_tensile_mpa"] = min(tensile) if tensile else None
    return rows


def get_batch(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(_SELECT + " WHERE b.code = ?", code, "mech test batch", "batch code")
    return _decorate(store, [row])[0]


def list_batches(store: Store, heat_code: str | None = None, status: str | None = None) -> Rows:
    rows = store.filtered(
        _SELECT,
        [
            ("h.code = ?", heat_code.strip() if heat_code else None),
            specs.member_filter("b.status = ?", status, specs.MECH_BATCH_STATUSES, "status"),
        ],
        "b.tested_on DESC, b.code",
    )
    return _decorate(store, rows)


def _verdict(
    tensile_mpa: int | None,
    yield_mpa: int | None,
    elongation_bp: int | None,
    min_tensile_mpa: int,
    min_yield_mpa: int,
    min_elongation_bp: int,
) -> str:
    checks = (
        (tensile_mpa, min_tensile_mpa),
        (yield_mpa, min_yield_mpa),
        (elongation_bp, min_elongation_bp),
    )
    for measured, minimum in checks:
        if minimum and (measured is None or measured < minimum):
            return "fail"
    return "pass"


def record_specimen(
    store: Store,
    actor: str | None,
    code: str,
    batch_code: str,
    kind: str,
    source: str,
    tensile_mpa: int | None = None,
    yield_mpa: int | None = None,
    elongation_bp: int | None = None,
    hardness_hb: int | None = None,
    impact_j: int | None = None,
    min_tensile_mpa: int = 0,
    min_yield_mpa: int = 0,
    min_elongation_bp: int = 0,
) -> dict[str, Any]:
    """Record one specimen on an open batch; its verdict is derived
    from measured values against the stated minima."""
    cleaned = clean_code(code, "specimen code")
    chosen_kind = specs.check_member(kind, specs.MECH_TEST_KINDS, "test kind")
    chosen_source = specs.check_member(source, specs.SPECIMEN_SOURCES, "specimen source")
    measured = (tensile_mpa, yield_mpa, elongation_bp, hardness_hb, impact_j)
    if all(value is None for value in measured):
        raise ValidationError("a specimen needs at least one measured value")
    for value, label in zip(
        measured,
        ("tensile", "yield", "elongation", "hardness", "impact"),
        strict=True,
    ):
        if value is not None:
            require_non_negative(value, f"{label} value")
    for minimum, label in (
        (min_tensile_mpa, "minimum tensile"),
        (min_yield_mpa, "minimum yield"),
        (min_elongation_bp, "minimum elongation"),
    ):
        require_non_negative(minimum, label)
    verdict = _verdict(
        tensile_mpa,
        yield_mpa,
        elongation_bp,
        min_tensile_mpa,
        min_yield_mpa,
        min_elongation_bp,
    )
    with store.audited(actor, "record_specimen", "mech_test_batch", batch_code) as entry:
        batch = get_batch(store, batch_code)
        entry.code = batch["code"]
        if batch["status"] != "open":
            raise ConflictError(
                f"batch {batch['code']} is {batch['status']}; "
                "specimens are recorded while it is open"
            )
        entry.detail = f"kind={chosen_kind} verdict={verdict}"
        store.insert_unique(
            "INSERT INTO mech_specimens (code, batch_id, kind, source, tensile_mpa, "
            "yield_mpa, elongation_bp, hardness_hb, impact_j, min_tensile_mpa, "
            "min_yield_mpa, min_elongation_bp, verdict, actor, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                cleaned,
                batch["id"],
                chosen_kind,
                chosen_source,
                tensile_mpa,
                yield_mpa,
                elongation_bp,
                hardness_hb,
                impact_j,
                min_tensile_mpa,
                min_yield_mpa,
                min_elongation_bp,
                verdict,
                entry.actor,
                utc_now(),
            ),
            "mech specimen",
            cleaned,
        )
    return get_batch(store, batch_code)


def complete_batch(
    store: Store, actor: str | None, code: str, completed_on: str | None = None
) -> dict[str, Any]:
    """Close an open batch with at least one specimen; the result is
    fail when any specimen failed, pass otherwise."""
    day = date_or_today(completed_on, "completed on")
    with store.audited(actor, "complete", "mech_test_batch", code) as entry:
        batch = get_batch(store, code)
        entry.code = batch["code"]
        if batch["status"] != "open":
            raise ConflictError(
                f"batch {batch['code']} is {batch['status']}; only an open batch completes"
            )
        if not batch["specimens"]:
            raise ConflictError(f"batch {batch['code']} has no specimens to judge")
        if day < str(batch["tested_on"]):
            raise ValidationError(f"completed on {day} is before tested on {batch['tested_on']}")
        result = "fail" if batch["failed_count"] else "pass"
        entry.detail = f"result={result} specimens={batch['specimen_count']}"
        store.conn.execute(
            "UPDATE mech_test_batches SET status = 'completed', result = ?, "
            "completed_on = ? WHERE id = ?",
            (result, day, batch["id"]),
        )
    return get_batch(store, code)


def mechanical_report(store: Store) -> dict[str, Any]:
    """Batch pass rate and average tensile strength by alloy, counted
    from recorded specimens only."""
    totals = store.aggregate(
        "SELECT COUNT(*) AS batches, SUM(status = 'open') AS open_count, "
        "SUM(status = 'completed') AS completed, SUM(result = 'fail') AS failed "
        "FROM mech_test_batches"
    )
    completed = int(totals["completed"] or 0)
    failed = int(totals["failed"] or 0)
    by_alloy = store.rows(
        "SELECT b.alloy_code, COUNT(s.id) AS specimens, "
        "CAST(AVG(s.tensile_mpa) AS INTEGER) AS avg_tensile_mpa, "
        "MIN(s.tensile_mpa) AS min_tensile_mpa, SUM(s.verdict = 'fail') AS failed "
        "FROM mech_test_batches b JOIN mech_specimens s ON s.batch_id = b.id "
        "WHERE b.alloy_code != '' AND s.tensile_mpa IS NOT NULL "
        "GROUP BY b.alloy_code ORDER BY b.alloy_code"
    )
    return {
        "batches": int(totals["batches"]),
        "open": int(totals["open_count"] or 0),
        "completed": completed,
        "failed": failed,
        "pass_rate_bp": (completed - failed) * 10_000 // completed if completed else 0,
        "by_alloy": by_alloy,
    }
