"""Sand reclamation: thermal and mechanical recovery of used
foundry sand.

Each reclaimer records its recovery-rate floor and the
loss-on-ignition ceiling for reclaimed sand. A batch is judged
on both; energy use is priced per tonne recovered so reclaimed
sand can be compared with new sand honestly."""

from typing import Any

from meltmark import specs
from meltmark.errors import ValidationError
from meltmark.store import Rows, Store
from meltmark.units import clean_code, clean_text, require_positive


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
