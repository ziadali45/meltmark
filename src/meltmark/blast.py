"""Shot blast and surface preparation.

Each machine records its media and the surface-profile window it
must hold. A blast run records part, quantity, minutes, achieved
cleanliness grade and measured profile; the verdict derives from
the profile window, and media consumption per blasted tonne
derives from top-ups against run mass, so media breakdown shows
as rising consumption rather than opinion."""

from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Rows, Store
from meltmark.units import clean_code, clean_text, date_or_today, require_positive


def register_machine(
    store: Store,
    actor: str | None,
    code: str,
    name: str,
    kind: str,
    media_kind: str,
    media_size_milli_mm: int,
    wheel_kw_milli: int = 0,
    profile_min_milli_mm: int = 0,
    profile_max_milli_mm: int = 0,
    notes: str = "",
) -> dict[str, Any]:
    """Register one blast machine with its media and profile window."""
    cleaned = clean_code(code, "blast machine code")
    chosen = specs.check_member(kind, specs.BLAST_MACHINE_KINDS, "blast machine kind")
    media = specs.check_member(media_kind, specs.MEDIA_KINDS, "media kind")
    require_positive(media_size_milli_mm, "media size milli-mm")
    if wheel_kw_milli < 0:
        raise ValidationError("wheel power must not be negative")
    if profile_min_milli_mm < 0 or profile_max_milli_mm < profile_min_milli_mm:
        raise ValidationError(
            f"profile window must satisfy 0 <= min <= max, "
            f"got {profile_min_milli_mm}..{profile_max_milli_mm}"
        )
    store.insert_audited(
        actor,
        "blast_machine",
        cleaned,
        f"kind={chosen} media={media}",
        "blast_machines",
        {
            "code": cleaned,
            "name": clean_text(name, "machine name"),
            "kind": chosen,
            "status": "standby",
            "media_kind": media,
            "media_size_milli_mm": media_size_milli_mm,
            "wheel_kw_milli": wheel_kw_milli,
            "profile_min_milli_mm": profile_min_milli_mm,
            "profile_max_milli_mm": profile_max_milli_mm,
            "notes": notes.strip(),
        },
        "blast machine",
    )
    return machine(store, cleaned)


def _with_runs(store: Store, rows: Rows) -> Rows:
    store.attach_children(rows, "blast_runs", "machine_id", "runs", "run_on, code")
    store.attach_children(rows, "media_topups", "machine_id", "topups", "topped_on, code")
    for row in rows:
        runs = row["runs"]
        row["run_count"] = len(runs)
        row["blasted_quantity"] = sum(int(run["quantity"]) for run in runs)
        row["blast_minutes"] = sum(int(run["minutes"]) for run in runs)
        row["failed_runs"] = [run for run in runs if run["verdict"] == "fail"]
        row["media_topup_kg"] = sum(int(topup["kg"]) for topup in row["topups"])
        row["media_cost_cents"] = sum(int(topup["cost_cents"]) for topup in row["topups"])
    return rows


def machine(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT * FROM blast_machines WHERE code = ?",
        code,
        "blast machine",
        "blast machine code",
    )
    return _with_runs(store, [row])[0]


def machines(store: Store, kind: str | None = None, status: str | None = None) -> Rows:
    rows = store.filtered(
        "SELECT * FROM blast_machines",
        [
            specs.member_filter("kind = ?", kind, specs.BLAST_MACHINE_KINDS, "kind"),
            specs.member_filter("status = ?", status, specs.BLAST_MACHINE_STATUSES, "status"),
        ],
        "code",
    )
    return _with_runs(store, rows)


def profile_verdict(machine_row: dict[str, Any], profile_milli_mm: int) -> str:
    """Pass when the measured profile lies in the machine's
    recorded window; a zero window means profile is not judged."""
    low = int(machine_row["profile_min_milli_mm"])
    high = int(machine_row["profile_max_milli_mm"])
    if high == 0:
        return "pass"
    return "pass" if low <= profile_milli_mm <= high else "fail"


def record_run(
    store: Store,
    actor: str | None,
    code: str,
    machine_code: str,
    part_number: str,
    quantity: int,
    minutes: int,
    grade: str,
    profile_milli_mm: int = 0,
    run_on: str | None = None,
) -> dict[str, Any]:
    """Record one blast run; the verdict derives from measured
    profile against the machine's recorded window."""
    cleaned = clean_code(code, "blast run code")
    chosen = specs.check_member(grade, specs.CLEANLINESS_GRADES, "cleanliness grade")
    require_positive(quantity, "quantity")
    require_positive(minutes, "blast minutes")
    if profile_milli_mm < 0:
        raise ValidationError("profile must not be negative")
    day = date_or_today(run_on, "run on")
    with store.audited(actor, "blast_run", "blast_machine", machine_code) as entry:
        row = machine(store, machine_code)
        entry.code = row["code"]
        if row["status"] == "retired":
            raise ConflictError(f"blast machine {row['code']} is retired; runs closed")
        verdict = profile_verdict(row, profile_milli_mm)
        entry.detail = f"run={cleaned} grade={chosen} verdict={verdict}"
        store.insert_audited_row(
            entry,
            "blast_runs",
            {
                "code": cleaned,
                "machine_id": row["id"],
                "part_number": clean_text(part_number, "part number"),
                "quantity": quantity,
                "run_on": day,
                "minutes": minutes,
                "grade": chosen,
                "profile_milli_mm": profile_milli_mm,
                "verdict": verdict,
            },
            "blast run",
            cleaned,
        )
    result = machine(store, machine_code)
    result["recorded_run"] = {"code": cleaned, "verdict": verdict}
    return result


def top_up_media(
    store: Store,
    actor: str | None,
    code: str,
    machine_code: str,
    kg: int,
    topped_on: str | None = None,
    cost_cents: int = 0,
    notes: str = "",
) -> dict[str, Any]:
    """Record one media top-up with its cost, feeding the media
    consumption rate on the report."""
    cleaned = clean_code(code, "media top-up code")
    require_positive(kg, "top-up kg")
    if cost_cents < 0:
        raise ValidationError("top-up cost must not be negative")
    day = date_or_today(topped_on, "topped on")
    with store.audited(actor, "media_topup", "blast_machine", machine_code) as entry:
        row = machine(store, machine_code)
        entry.code = row["code"]
        if row["status"] == "retired":
            raise ConflictError(f"blast machine {row['code']} is retired; top-ups closed")
        entry.detail = f"topup={cleaned} kg={kg} cost_cents={cost_cents}"
        store.insert_audited_row(
            entry,
            "media_topups",
            {
                "code": cleaned,
                "machine_id": row["id"],
                "topped_on": day,
                "kg": kg,
                "cost_cents": cost_cents,
                "notes": notes.strip(),
            },
            "media top-up",
            cleaned,
        )
    return machine(store, machine_code)


def set_machine_status(store: Store, actor: str | None, code: str, status: str) -> dict[str, Any]:
    """Move a machine between running, standby, maintenance and
    retired. A retired machine is terminal."""
    chosen = specs.check_member(status, specs.BLAST_MACHINE_STATUSES, "status")
    with store.audited(actor, "blast_status", "blast_machine", code) as entry:
        row = machine(store, code)
        entry.code = row["code"]
        if row["status"] == "retired" and chosen != "retired":
            raise ConflictError(f"blast machine {row['code']} is retired; status is final")
        entry.detail = f"status {row['status']} -> {chosen}"
        store.conn.execute("UPDATE blast_machines SET status = ? WHERE id = ?", (chosen, row["id"]))
    return machine(store, code)


def blast_report(store: Store) -> dict[str, Any]:
    """Machines by status, failed-profile runs, media consumption
    per blasted unit and media spend."""
    rows = machines(store)
    per_machine = []
    for row in rows:
        quantity = int(row["blasted_quantity"])
        per_machine.append(
            {
                "code": row["code"],
                "status": row["status"],
                "runs": row["run_count"],
                "failed_runs": len(row["failed_runs"]),
                "media_topup_kg": row["media_topup_kg"],
                "media_kg_per_1000_units_milli": (
                    int(row["media_topup_kg"]) * 1_000_000 // quantity if quantity else None
                ),
            }
        )
    return {
        "machines": len(rows),
        "running": sum(1 for row in rows if row["status"] == "running"),
        "failed_runs": sum(len(row["failed_runs"]) for row in rows),
        "media_topup_kg": sum(int(row["media_topup_kg"]) for row in rows),
        "media_cost_cents": sum(int(row["media_cost_cents"]) for row in rows),
        "per_machine": per_machine,
    }
