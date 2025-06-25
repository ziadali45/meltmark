"""Sand reclamation: thermal and mechanical recovery of used
foundry sand.

Each reclaimer records its recovery-rate floor and the
loss-on-ignition ceiling for reclaimed sand. A batch is judged
on both; energy use is priced per tonne recovered so reclaimed
sand can be compared with new sand honestly."""

from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Rows, Store
from meltmark.units import clean_code, clean_text, date_or_today, require_positive


def register_reclaimer(
    store: Store,
    actor: str | None,
    code: str,
    name: str,
    kind: str,
    capacity_kg_per_hour: int,
    recovery_min_bp: int = 8000,
    loi_max_bp: int = 100,
    notes: str = "",
) -> dict[str, Any]:
    """Register one sand reclaimer with its quality limits."""
    cleaned = clean_code(code, "reclaimer code")
    chosen = specs.check_member(kind, specs.RECLAIMER_KINDS, "kind")
    require_positive(capacity_kg_per_hour, "capacity kg per hour")
    if not 0 < recovery_min_bp <= 10_000:
        raise ValidationError("recovery floor must be within 1..10000 bp")
    require_positive(loi_max_bp, "LOI ceiling bp")
    store.insert_audited(
        actor,
        "reclaimer",
        cleaned,
        f"kind={chosen} capacity_kg_per_hour={capacity_kg_per_hour}",
        "reclaimers",
        {
            "code": cleaned,
            "name": clean_text(name, "reclaimer name"),
            "kind": chosen,
            "status": "standby",
            "capacity_kg_per_hour": capacity_kg_per_hour,
            "recovery_min_bp": recovery_min_bp,
            "loi_max_bp": loi_max_bp,
            "notes": notes.strip(),
        },
        "reclaimer",
    )
    return reclaimer(store, cleaned)


def _with_batches(store: Store, rows: Rows) -> Rows:
    store.attach_children(rows, "reclaim_batches", "reclaimer_id", "batches", "run_on, code")
    store.attach_children(rows, "reclaim_energy", "reclaimer_id", "energy", "used_on, code")
    for row in rows:
        batches = row["batches"]
        row["batch_count"] = len(batches)
        row["input_kg"] = sum(int(b["input_kg"]) for b in batches)
        row["output_kg"] = sum(int(b["output_kg"]) for b in batches)
        row["recovery_bp"] = (
            row["output_kg"] * 10_000 // row["input_kg"] if row["input_kg"] else None
        )
        row["action_batches"] = sum(1 for b in batches if b["verdict"] == "action_required")
        row["energy_kwh_milli"] = sum(int(e["kwh_milli"]) for e in row["energy"])
        row["energy_cost_cents"] = sum(int(e["cost_cents"]) for e in row["energy"])
        row["energy_cents_per_tonne_milli"] = (
            row["energy_cost_cents"] * 1_000_000 // row["output_kg"] if row["output_kg"] else None
        )
    return rows


def reclaimer(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT * FROM reclaimers WHERE code = ?", code, "reclaimer", "reclaimer code"
    )
    return _with_batches(store, [row])[0]


def reclaimers(store: Store, kind: str | None = None, status: str | None = None) -> Rows:
    rows = store.filtered(
        "SELECT * FROM reclaimers",
        [
            specs.member_filter("kind = ?", kind, specs.RECLAIMER_KINDS, "kind"),
            specs.member_filter("status = ?", status, specs.RECLAIMER_STATUSES, "status"),
        ],
        "code",
    )
    return _with_batches(store, rows)


def judge_batch(
    row: dict[str, Any], input_kg: int, output_kg: int, loi_bp: int
) -> tuple[str, list[str], int]:
    """Verdict for one reclaim batch: recovery rate against the
    floor and loss-on-ignition against the ceiling."""
    recovery_bp = output_kg * 10_000 // input_kg
    flags: list[str] = []
    if recovery_bp < int(row["recovery_min_bp"]):
        flags.append("recovery_rate")
    if loi_bp > int(row["loi_max_bp"]):
        flags.append("loss_on_ignition")
    if flags:
        return "action_required", flags, recovery_bp
    if recovery_bp < int(row["recovery_min_bp"]) + 500:
        return "watch", ["recovery_watch"], recovery_bp
    if loi_bp > int(row["loi_max_bp"]) * 4 // 5:
        return "watch", ["loi_watch"], recovery_bp
    return "within", flags, recovery_bp


def record_batch(
    store: Store,
    actor: str | None,
    code: str,
    reclaimer_code: str,
    input_kg: int,
    output_kg: int,
    loi_bp: int = 0,
    run_on: str | None = None,
) -> dict[str, Any]:
    """Record one reclamation batch; recovery and LOI are judged
    against the reclaimer's recorded limits."""
    cleaned = clean_code(code, "reclaim batch code")
    require_positive(input_kg, "input kg")
    require_positive(output_kg, "output kg")
    if output_kg > input_kg:
        raise ValidationError("reclaimed output exceeds input sand")
    if loi_bp < 0:
        raise ValidationError("loss-on-ignition must not be negative")
    day = date_or_today(run_on, "run on")
    with store.audited(actor, "reclaim_batch", "reclaimer", reclaimer_code) as entry:
        row = reclaimer(store, reclaimer_code)
        entry.code = row["code"]
        if row["status"] == "retired":
            raise ConflictError(f"reclaimer {row['code']} is retired; batches closed")
        verdict, flags, recovery_bp = judge_batch(row, input_kg, output_kg, loi_bp)
        entry.detail = f"batch={cleaned} recovery_bp={recovery_bp} verdict={verdict}"
        store.insert_audited_row(
            entry,
            "reclaim_batches",
            {
                "code": cleaned,
                "reclaimer_id": row["id"],
                "run_on": day,
                "input_kg": input_kg,
                "output_kg": output_kg,
                "loi_bp": loi_bp,
                "verdict": verdict,
            },
            "reclaim batch",
            cleaned,
        )
    result = reclaimer(store, reclaimer_code)
    result["recorded_batch"] = {
        "code": cleaned,
        "verdict": verdict,
        "flags": flags,
        "recovery_bp": recovery_bp,
    }
    return result


def record_energy(
    store: Store,
    actor: str | None,
    code: str,
    reclaimer_code: str,
    kwh_milli: int,
    used_on: str | None = None,
    cost_cents: int = 0,
    notes: str = "",
) -> dict[str, Any]:
    """Record energy used by one reclaimer."""
    cleaned = clean_code(code, "reclaim energy code")
    require_positive(kwh_milli, "energy kWh milli")
    if cost_cents < 0:
        raise ValidationError("energy cost must not be negative")
    day = date_or_today(used_on, "used on")
    with store.audited(actor, "reclaim_energy", "reclaimer", reclaimer_code) as entry:
        row = reclaimer(store, reclaimer_code)
        entry.code = row["code"]
        if row["status"] == "retired":
            raise ConflictError(f"reclaimer {row['code']} is retired; energy closed")
        entry.detail = f"energy={cleaned} kwh_milli={kwh_milli} cost_cents={cost_cents}"
        store.insert_audited_row(
            entry,
            "reclaim_energy",
            {
                "code": cleaned,
                "reclaimer_id": row["id"],
                "used_on": day,
                "kwh_milli": kwh_milli,
                "cost_cents": cost_cents,
                "notes": notes.strip(),
            },
            "reclaim energy",
            cleaned,
        )
    return reclaimer(store, reclaimer_code)


def set_reclaimer_status(store: Store, actor: str | None, code: str, status: str) -> dict[str, Any]:
    """Move a reclaimer between running, standby, maintenance and
    retired. A retired reclaimer is terminal."""
    chosen = specs.check_member(status, specs.RECLAIMER_STATUSES, "status")
    with store.audited(actor, "reclaimer_status", "reclaimer", code) as entry:
        row = reclaimer(store, code)
        entry.code = row["code"]
        if row["status"] == "retired" and chosen != "retired":
            raise ConflictError(f"reclaimer {row['code']} is retired; status is final")
        entry.detail = f"status {row['status']} -> {chosen}"
        store.conn.execute("UPDATE reclaimers SET status = ? WHERE id = ?", (chosen, row["id"]))
    return reclaimer(store, code)


def reclaim_report(store: Store) -> dict[str, Any]:
    """Recovery rate, action batches and energy cost per tonne by
    reclaimer."""
    rows = reclaimers(store)
    return {
        "reclaimers": len(rows),
        "input_kg": sum(int(row["input_kg"]) for row in rows),
        "output_kg": sum(int(row["output_kg"]) for row in rows),
        "action_batches": sum(int(row["action_batches"]) for row in rows),
        "energy_cost_cents": sum(int(row["energy_cost_cents"]) for row in rows),
        "per_reclaimer": [
            {
                "code": row["code"],
                "kind": row["kind"],
                "recovery_bp": row["recovery_bp"],
                "action_batches": row["action_batches"],
                "energy_cents_per_tonne_milli": row["energy_cents_per_tonne_milli"],
            }
            for row in rows
        ],
    }
