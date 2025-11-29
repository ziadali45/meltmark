"""Steam traps: the silent energy leak of every plant room.

A trap failed open blows live steam straight to condensate;
the loss grows with orifice area and line pressure, so the
survey prices it. A trap failed closed waterlogs the coil or
tracer it drains and shows up as cold product, not as cost,
so it is named separately. Repairs close the loop: payback
is repair cost against the annual loss it stopped."""

from typing import Any

from meltmark import entities, specs, transitions
from meltmark.errors import ValidationError
from meltmark.store import Rows, Store
from meltmark.units import clean_code, clean_text

# Steam valued at three cents a kilogram, plant running
# eight thousand hours a year unless a survey says otherwise.
STEAM_CENTS_PER_KG = 3
RUNNING_HOURS_YEAR = 8000


def create_trap(
    store: Store,
    actor: str | None,
    code: str,
    location: str,
    kind: str,
    orifice_mm: int,
    pressure_kpa: int,
    notes: str = "",
) -> dict[str, Any]:
    """Register one steam trap on its line."""
    cleaned = clean_code(code, "trap code")
    checked_kind = specs.check_member(kind, specs.TRAP_KINDS, "trap kind")
    if orifice_mm <= 0 or pressure_kpa <= 0:
        raise ValidationError("orifice and pressure must be positive")
    store.insert_audited(
        actor,
        "steam_trap",
        cleaned,
        f"location={location.strip()} kind={checked_kind} pressure_kpa={pressure_kpa}",
        "steam_traps",
        {
            "code": cleaned,
            "location": clean_text(location, "location"),
            "kind": checked_kind,
            "orifice_mm": orifice_mm,
            "pressure_kpa": pressure_kpa,
            "status": "in_service",
            "notes": notes.strip(),
        },
        "steam trap",
    )
    return get_trap(store, cleaned)


def steam_loss_milli_kg_h(orifice_mm: int, pressure_kpa: int, condition: str) -> int:
    """Blow-through estimate for a failed-open trap: loss
    scales with orifice area and absolute pressure. A leaking
    trap passes a quarter of the open figure; a sound or
    failed-closed trap loses no steam at all."""
    full = orifice_mm * orifice_mm * pressure_kpa * 2
    if condition == "failed_open":
        return full
    if condition == "leaking":
        return full // 4
    return 0


def annual_loss_cents(loss_milli_kg_h: int, hours: int = RUNNING_HOURS_YEAR) -> int:
    """Price a continuous steam loss over a running year."""
    return loss_milli_kg_h * hours * STEAM_CENTS_PER_KG // 1000


def _decorate(store: Store, rows: Rows) -> Rows:
    store.attach_children(rows, "trap_surveys", "trap_id", "surveys", "surveyed_on, code")
    store.attach_children(rows, "trap_repairs", "trap_id", "repairs", "repaired_on, code")
    for row in rows:
        entities.summarise_children(
            row,
            "surveys",
            count_as="surveys_count",
            latest_fields={
                "latest_condition": "condition",
                "latest_loss_milli_kg_h": "steam_loss_milli_kg_h",
            },
            last_on=("last_surveyed_on", "surveyed_on"),
        )
        entities.summarise_children(
            row,
            "repairs",
            count_as="repairs_count",
            sum_fields={"repair_cost_cents": "cost_cents"},
            last_on=("last_repaired_on", "repaired_on"),
        )
        loss = int(row["latest_loss_milli_kg_h"] or 0)
        row["annual_loss_cents"] = annual_loss_cents(loss)
        row["failed"] = row["latest_condition"] in ("failed_open", "failed_closed", "leaking")
    return rows


get_trap = entities.code_getter("steam_traps", "steam trap", _decorate)
list_traps = entities.status_lister(
    "steam_traps", specs.TRAP_STATUSES, _decorate, order_by="location, code"
)

# In service, isolated for repair, retired; retired is final.
set_trap_status = transitions.status_setter(
    "steam_trap", "steam_traps", "steam trap", get_trap,
    specs.TRAP_STATUSES, final=("retired",),
    final_suffix="; status is final", action="steam_trap_status",
    allow_noop=True, detail_arrow=True,
)  # fmt: skip
