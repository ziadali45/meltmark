"""Molding sand: batches with declared test ranges, lab tests, stock
events, and consumption into molds.

Units are exact integers: moisture and clay in basis points, permeability
as the AFS number, green strength in deci-kPa. The documented rule for
mold preparation is strict: a batch may only be consumed into a mold when
its latest test is in spec; an untested or out-of-spec batch blocks, and
a passing test within a tenth of any range edge warns instead."""

from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store, utc_now
from meltmark.units import clean_code, clean_text, require_non_negative

# The four judged properties: (column stem, label, unit) for range checks.
PROPERTIES = (
    ("moisture_bp", "moisture", "bp"),
    ("permeability", "permeability", "AFS"),
    ("green_strength_dkpa", "green strength", "deci-kPa"),
    ("clay_bp", "clay content", "bp"),
)


def _check_range(label: str, low: int, high: int, ceiling: int) -> None:
    if not (0 <= low <= high <= ceiling):
        raise ValidationError(f"{label} range must satisfy 0 <= min <= max <= {ceiling}")


def create_batch(
    store: Store,
    actor: str | None,
    code: str,
    name: str,
    kind: str,
    moisture_bp: tuple[int, int],
    permeability: tuple[int, int],
    green_strength_dkpa: tuple[int, int],
    clay_bp: tuple[int, int],
    cost_cents_per_kg: int = 0,
) -> dict[str, Any]:
    """Register a sand batch with the ranges its tests are judged against.
    Stock starts at zero; preparation events add mass."""
    code = clean_code(code, "sand batch code")
    name = clean_text(name, "sand batch name")
    kind = specs.check_member(kind, specs.SAND_KINDS, "sand kind")
    _check_range("moisture", *moisture_bp, 10_000)
    _check_range("permeability", *permeability, 1_000)
    _check_range("green strength", *green_strength_dkpa, 10_000)
    _check_range("clay content", *clay_bp, 10_000)
    require_non_negative(cost_cents_per_kg, "sand cost per kg")
    with store.mutation(actor) as who:
        store.insert_unique(
            "INSERT INTO sand_batches (code, name, kind, cost_cents_per_kg, "
            "moisture_min_bp, moisture_max_bp, permeability_min, permeability_max, "
            "green_strength_min_dkpa, green_strength_max_dkpa, clay_min_bp, "
            "clay_max_bp, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                code,
                name,
                kind,
                cost_cents_per_kg,
                moisture_bp[0],
                moisture_bp[1],
                permeability[0],
                permeability[1],
                green_strength_dkpa[0],
                green_strength_dkpa[1],
                clay_bp[0],
                clay_bp[1],
                utc_now(),
            ),
            "sand batch",
            code,
        )
        store.audit(who, "create", "sand_batch", code, f"kind={kind}")
    return get_batch(store, code)


def _latest_test(store: Store, batch_id: int) -> dict[str, Any] | None:
    return store.one(
        "SELECT * FROM sand_tests WHERE batch_id = ? ORDER BY tested_at DESC, id DESC LIMIT 1",
        (batch_id,),
    )


def get_batch(store: Store, code: str) -> dict[str, Any]:
    code = clean_code(code, "sand batch code")
    row = store.one_or_raise(
        "SELECT * FROM sand_batches WHERE code = ?", (code,), "sand batch", code
    )
    row["latest_test"] = _latest_test(store, int(row["id"]))
    row["usable"] = (
        row["status"] == "active"
        and row["latest_test"] is not None
        and row["latest_test"]["verdict"] == "in_spec"
    )
    return row


def list_batches(
    store: Store, kind: str | None = None, status: str | None = None
) -> list[dict[str, Any]]:
    rows = store.filtered(
        "SELECT b.*, (SELECT verdict FROM sand_tests t WHERE t.batch_id = b.id "
        "ORDER BY t.tested_at DESC, t.id DESC LIMIT 1) AS latest_verdict "
        "FROM sand_batches b",
        [
            specs.member_filter("b.kind = ?", kind, specs.SAND_KINDS, "sand kind"),
            specs.member_filter("b.status = ?", status, specs.SAND_BATCH_STATUSES, "status"),
        ],
        "b.code",
    )
    return rows


def set_batch_status(store: Store, actor: str | None, code: str, status: str) -> dict[str, Any]:
    status = specs.check_member(status, specs.SAND_BATCH_STATUSES, "status")
    with store.mutation(actor) as who:
        batch = get_batch(store, code)
        if batch["status"] == status:
            raise ConflictError(f"sand batch {batch['code']} is already {status}")
        store.conn.execute("UPDATE sand_batches SET status = ? WHERE id = ?", (status, batch["id"]))
        store.audit(who, "set_status", "sand_batch", batch["code"], f"status={status}")
    return get_batch(store, code)
