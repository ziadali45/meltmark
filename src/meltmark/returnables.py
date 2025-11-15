"""Returnable packaging: stillages, pallets and crates that go
out to customers on deposit and come back.

Units out is arithmetic over movements: out minus back minus
lost. Sending more than the owned fleet minus
units already out is refused, and returns cannot exceed what
is out, so the deposit balance always ties to real units."""

from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Rows, Store
from meltmark.units import clean_code, date_or_today


def create_type(
    store: Store,
    actor: str | None,
    code: str,
    kind: str,
    deposit_cents: int = 0,
    owned: int = 0,
    notes: str = "",
) -> dict[str, Any]:
    """Register one returnable packaging type and its fleet."""
    cleaned = clean_code(code, "returnable code")
    if kind not in specs.RETURNABLE_KINDS:
        raise ValidationError(f"kind must be one of {', '.join(specs.RETURNABLE_KINDS)}")
    if deposit_cents < 0 or owned < 0:
        raise ValidationError("deposit and owned fleet must not be negative")
    store.insert_audited(
        actor,
        "returnable_type",
        cleaned,
        f"kind={kind} owned={owned} deposit_cents={deposit_cents}",
        "returnable_types",
        {
            "code": cleaned,
            "kind": kind,
            "deposit_cents": deposit_cents,
            "owned": owned,
            "notes": notes.strip(),
        },
        "returnable type",
    )
    return get_type(store, cleaned)


def _decorate(store: Store, rows: Rows) -> Rows:
    store.attach_children(rows, "returnable_movements", "type_id", "movements", "moved_on, code")
    for row in rows:
        totals = {m: 0 for m in specs.RETURNABLE_MOVEMENTS}
        for move in row["movements"]:
            totals[str(move["movement"])] += int(move["quantity"])
        out = totals["out"] - totals["back"] - totals["lost"]
        row["sent"] = totals["out"]
        row["returned"] = totals["back"]
        row["lost"] = totals["lost"]
        row["units_out"] = out
        row["on_site"] = int(row["owned"]) - out - totals["lost"] - totals["scrapped"]
        row["deposit_owed_cents"] = out * int(row["deposit_cents"])
        row["return_rate_bp"] = totals["back"] * 10000 // totals["out"] if totals["out"] else None
    return rows


def get_type(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT * FROM returnable_types WHERE code = ?", code, "returnable", "returnable code"
    )
    return _decorate(store, [row])[0]


def list_types(store: Store, kind: str | None = None) -> Rows:
    rows = store.filtered(
        "SELECT * FROM returnable_types",
        [specs.member_filter("kind = ?", kind, specs.RETURNABLE_KINDS, "kind")],
        "kind, code",
    )
    return _decorate(store, rows)


def record_movement(
    store: Store,
    actor: str | None,
    code: str,
    type_code: str,
    movement: str,
    quantity: int,
    customer_code: str = "",
    moved_on: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Move units out, back, lost or scrapped within the fleet."""
    if movement not in specs.RETURNABLE_MOVEMENTS:
        raise ValidationError(f"movement must be one of {', '.join(specs.RETURNABLE_MOVEMENTS)}")
    if quantity <= 0:
        raise ValidationError("quantity must be positive")
    kind_row = get_type(store, type_code)
    if movement == "out" and quantity > int(kind_row["on_site"]):
        raise ConflictError(f"only {kind_row['on_site']} units of {kind_row['code']} on site")
    if movement in ("back", "lost") and quantity > int(kind_row["units_out"]):
        raise ConflictError(f"only {kind_row['units_out']} units of {kind_row['code']} out")
    if movement == "scrapped" and quantity > int(kind_row["on_site"]):
        raise ConflictError(f"only {kind_row['on_site']} units of {kind_row['code']} on site")
    store.insert_audited(
        actor,
        "returnable_movement",
        clean_code(code, "movement code"),
        f"type={kind_row['code']} {movement} x{quantity}",
        "returnable_movements",
        {
            "code": clean_code(code, "movement code"),
            "type_id": kind_row["id"],
            "movement": movement,
            "quantity": quantity,
            "customer_code": customer_code.strip(),
            "moved_on": date_or_today(moved_on, "movement date"),
            "notes": notes.strip(),
        },
        "returnable movement",
    )
    return get_type(store, str(kind_row["code"]))


def report(store: Store) -> dict[str, Any]:
    """Fleet position and deposit owed across returnables."""
    types = list_types(store)
    return {
        "types": len(types),
        "owned": sum(int(t["owned"]) for t in types),
        "units_out": sum(int(t["units_out"]) for t in types),
        "on_site": sum(int(t["on_site"]) for t in types),
        "lost": sum(int(t["lost"]) for t in types),
        "deposit_owed_cents": sum(int(t["deposit_owed_cents"]) for t in types),
        "low_return": [
            {"code": t["code"], "return_rate_bp": t["return_rate_bp"]}
            for t in types
            if t["return_rate_bp"] is not None and int(t["return_rate_bp"]) < 8000
        ],
        "by_type": [
            {
                "code": t["code"],
                "kind": t["kind"],
                "units_out": t["units_out"],
                "deposit_owed_cents": t["deposit_owed_cents"],
            }
            for t in types
        ],
    }
