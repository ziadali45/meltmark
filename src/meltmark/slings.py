"""Lifting slings: rated capacity derated by included angle,
thorough examinations on a calendar interval, and failed
slings quarantined until a pass returns them."""

from typing import Any

from meltmark import entities, specs
from meltmark.errors import ValidationError
from meltmark.store import Rows, Store
from meltmark.units import as_of_date, clean_code, date_or_today, parse_date, require_positive

# Included-angle derating in basis points of rated capacity:
# vertical, 60 degrees, 90 degrees, 120 degrees.
ANGLE_DERATING_BP = {0: 10_000, 60: 8_660, 90: 7_070, 120: 5_000}


def create_sling(
    store: Store,
    actor: str | None,
    code: str,
    kind: str,
    rated_kg: int,
    legs: int = 1,
    exam_interval_days: int = 180,
    cost_cents: int = 0,
    notes: str = "",
) -> dict[str, Any]:
    """Register one lifting sling."""
    cleaned = clean_code(code, "sling code")
    checked = specs.check_member(kind, specs.SLING_KINDS, "sling kind")
    store.insert_audited(
        actor,
        "lifting_sling",
        cleaned,
        f"kind={checked} rated_kg={rated_kg}",
        "lifting_slings",
        {
            "code": cleaned,
            "kind": checked,
            "rated_kg": require_positive(rated_kg, "rated kg"),
            "legs": require_positive(legs, "legs"),
            "exam_interval_days": require_positive(exam_interval_days, "exam interval days"),
            "cost_cents": cost_cents,
            "status": "in_service",
            "notes": notes.strip(),
        },
        "lifting sling",
    )
    return get_sling(store, cleaned)


def _decorate(store: Store, rows: Rows) -> Rows:
    store.attach_children(rows, "sling_exams", "sling_id", "exams", "examined_on, code")
    day = as_of_date(None)
    for row in rows:
        exams = row["exams"]
        row["exams_count"] = len(exams)
        row["last_result"] = exams[-1]["result"] if exams else None
        if exams:
            last = parse_date(str(exams[-1]["examined_on"]), "examined date")
            row["days_since_exam"] = (day - last).days
            row["exam_due"] = row["days_since_exam"] >= int(row["exam_interval_days"])
        else:
            row["days_since_exam"] = None
            row["exam_due"] = True
    return rows


get_sling = entities.code_getter("lifting_slings", "lifting sling", _decorate)
list_slings = entities.status_lister("lifting_slings", specs.SLING_STATUSES, _decorate, "code")


def derated_capacity_kg(sling: dict[str, Any], angle_degrees: int) -> int:
    """Usable capacity at an included sling angle."""
    if angle_degrees not in ANGLE_DERATING_BP:
        raise ValidationError(
            f"angle must be one of {sorted(ANGLE_DERATING_BP)}, got {angle_degrees}"
        )
    return int(sling["rated_kg"]) * ANGLE_DERATING_BP[angle_degrees] // 10_000


def plan_lift(store: Store, code: str, load_kg: int, angle_degrees: int = 60) -> dict[str, Any]:
    """Judge one planned lift against derated capacity and
    examination currency."""
    sling = get_sling(store, code)
    capacity = derated_capacity_kg(sling, angle_degrees)
    reasons = []
    if sling["status"] != "in_service":
        reasons.append(f"sling is {sling['status']}")
    if sling["exam_due"]:
        reasons.append("thorough examination due")
    if load_kg > capacity:
        reasons.append("load exceeds derated capacity")
    return {
        "code": sling["code"],
        "load_kg": load_kg,
        "angle_degrees": angle_degrees,
        "capacity_kg": capacity,
        "utilisation_bp": load_kg * 10_000 // capacity if capacity else 0,
        "approved": not reasons,
        "reasons": reasons,
    }


def record_exam(
    store: Store,
    actor: str | None,
    code: str,
    sling_code: str,
    result: str,
    examined_on: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Record a thorough examination; a fail quarantines
    the sling, a pass returns a quarantined one."""
    cleaned = clean_code(code, "sling exam code")
    checked = specs.check_member(result, specs.SLING_RESULTS, "sling result")
    sling = get_sling(store, sling_code)
    if sling["status"] == "retired":
        raise ValidationError(f"sling {sling['code']} is retired")
    store.insert_audited(
        actor,
        "sling_exam",
        cleaned,
        f"sling={sling['code']} result={checked}",
        "sling_exams",
        {
            "code": cleaned,
            "sling_id": sling["id"],
            "result": checked,
            "examined_on": date_or_today(examined_on, "examined date"),
            "notes": notes.strip(),
        },
        "sling exam",
    )
    target = "quarantined" if checked == "fail" else "in_service"
    if sling["status"] != target:
        with store.audited(actor, "sling_status", "lifting_sling", str(sling["code"])) as entry:
            entry.detail = f"{sling['status']}->{target}"
            store.conn.execute(
                "UPDATE lifting_slings SET status = ? WHERE id = ?", (target, sling["id"])
            )
    return get_sling(store, str(sling["code"]))


def report(store: Store) -> dict[str, Any]:
    """Sling picture: census, examination-due and
    quarantined slings."""
    slings = list_slings(store)
    return {
        "slings": len(slings),
        "by_status": {
            status: sum(1 for sling in slings if sling["status"] == status)
            for status in specs.SLING_STATUSES
        },
        "exam_due": [sling["code"] for sling in slings if sling["exam_due"]],
        "quarantined": [sling["code"] for sling in slings if sling["status"] == "quarantined"],
        "total_rated_kg": sum(
            int(sling["rated_kg"]) for sling in slings if sling["status"] == "in_service"
        ),
    }
