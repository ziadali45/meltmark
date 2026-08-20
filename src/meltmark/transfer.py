"""JSON import. Export lives in exporting.py.

Import runs in one transaction with a savepoint per row: good rows land,
bad rows are reported by position and reason, and the result is partial
(exit 1) rather than a silent success."""

from collections.abc import Callable
from typing import Any

from meltmark import alloys, customers, furnaces, heats, orders, pipeline, specs, tooling
from meltmark.bundle_rows import integer as _int
from meltmark.bundle_rows import opt_int as _opt_int
from meltmark.bundle_rows import opt_text as _opt_text
from meltmark.bundle_rows import resolve
from meltmark.bundle_rows import row as _row
from meltmark.bundle_rows import text as _text
from meltmark.bundle_schema import validate_bundle_envelope
from meltmark.errors import MeltmarkError, ValidationError
from meltmark.exporting import SUPPORTED_BUNDLE_VERSIONS
from meltmark.importing_checklists import (
    CLAIM_SECTIONS,
    COMPLAINT_SECTIONS,
    CONTAINMENT_SECTIONS,
    DEVIATION_SECTIONS,
    EIGHT_D_SECTIONS,
    FAI_SECTIONS,
    INTERNAL_AUDIT_SECTIONS,
    LPA_SECTIONS,
    MSA_SECTIONS,
    PACKAGING_SECTIONS,
    PPAP_SECTIONS,
    SWITCHING_SECTIONS,
    WARRANTY_SECTIONS,
)
from meltmark.importing_commercial import COMMERCIAL_REFERENCE_SECTIONS, COMMERCIAL_SECTIONS
from meltmark.importing_customer import (
    AGREEMENT_SECTIONS,
    CHARACTERISTIC_SECTIONS,
    CUSTOMER_SECTIONS,
    REQUIREMENT_SECTIONS,
    SUPPLIER_PPAP_SECTIONS,
    UNCERTAINTY_SECTIONS,
)
from meltmark.importing_depth import (
    CREW_SECTIONS,
    DEPTH_SECTIONS,
    LINE_SECTIONS,
    LOCATION_SECTIONS,
    RETURN_SECTIONS,
    SAFETY_RMA_SECTIONS,
    TREATMENT_SECTIONS,
    TRIAL_SECTIONS,
    WELD_SECTIONS,
)
from meltmark.importing_growth import GROWTH_SECTIONS
from meltmark.importing_launch import (
    APQP_SECTIONS,
    CAPACITY_SECTIONS,
    CARBON_SECTIONS,
    ENERGY_MGMT_SECTIONS,
    HANDOVER_SECTIONS,
    HEAT_TREATMENT_SECTIONS,
    PLANNING_SECTIONS,
    QUALITY_COST_SECTIONS,
    REFRACTORY_SECTIONS,
    SCORECARD_SECTIONS,
    SUPPLIER_DEV_SECTIONS,
    VALIDATION_SECTIONS,
)
from meltmark.importing_operations import (
    LPA_SCHEDULING_SECTIONS,
    MATERIAL_LOT_SECTIONS,
    OEE_SECTIONS,
    OPERATION_SECTIONS,
)
from meltmark.importing_plant import PLANT_SECTIONS
from meltmark.importing_production import PRODUCTION_SECTIONS
from meltmark.importing_quality import (
    CALIBRATION_SECTIONS,
    DOCUMENT_SECTIONS,
    ENGINEERING_SECTIONS,
    ENVIRONMENT_SECTIONS,
    FMEA_SECTIONS,
    RECALL_SECTIONS,
    SUPPLIER_QUALITY_SECTIONS,
    TRAINING_SECTIONS,
    WAREHOUSE_SECTIONS,
)
from meltmark.importing_shop import (
    CAMPAIGN_SECTIONS,
    CORE_SECTIONS,
    PATTERN_SECTIONS,
    SPC_COUNT_COST_SECTIONS,
)
from meltmark.store import Store


def _import_alloy(store: Store, actor: str, raw: Any, index: int) -> None:
    row = _row(
        raw,
        "alloys",
        index,
        {
            "code",
            "name",
            "family",
            "status",
            "melt_temp_c",
            "pour_temp_c",
            "hardness_min_hb",
            "hardness_max_hb",
            "chemistry",
        },
    )
    alloys.create_alloy(
        store,
        actor,
        _text(row, "code"),
        _text(row, "name"),
        _text(row, "family"),
        _opt_int(row, "melt_temp_c"),
        _opt_int(row, "pour_temp_c"),
    )
    chemistry = row.get("chemistry", [])
    if not isinstance(chemistry, list):
        raise ValidationError(f"alloys[{index}].chemistry must be a list")
    for j, item in enumerate(chemistry):
        spec = _row(
            item, f"alloys[{index}].chemistry", j, {"element", "min_bp", "max_bp", "target_bp"}
        )
        alloys.set_chemistry(
            store,
            actor,
            _text(row, "code"),
            _text(spec, "element"),
            _int(spec, "min_bp"),
            _int(spec, "max_bp"),
            _opt_int(spec, "target_bp"),
        )
    if row.get("hardness_min_hb") is not None:
        alloys.set_hardness_spec(
            store,
            actor,
            _text(row, "code"),
            _int(row, "hardness_min_hb"),
            _int(row, "hardness_max_hb"),
        )
    status = row.get("status", "active")
    if status != "active":
        alloys.set_status(store, actor, _text(row, "code"), _text(row, "status"))


def _import_customer(store: Store, actor: str, raw: Any, index: int) -> None:
    row = _row(raw, "customers", index, {"code", "name", "contact"})
    customers.create_customer(
        store, actor, _text(row, "code"), _text(row, "name"), _opt_text(row, "contact") or ""
    )


def _import_tooling(store: Store, actor: str, raw: Any, index: int) -> None:
    row = _row(
        raw,
        "tooling",
        index,
        {"code", "kind", "name", "alloy_code", "cavities", "material", "status"},
    )
    tooling.create_tooling(
        store,
        actor,
        _text(row, "code"),
        _text(row, "kind"),
        _text(row, "name"),
        alloy_code=_opt_text(row, "alloy_code"),
        cavities=_int(row, "cavities") if "cavities" in row else 1,
        material=_opt_text(row, "material") or "other",
    )
    if row.get("status", "available") != "available":
        tooling.set_status(store, actor, _text(row, "code"), _text(row, "status"))


def _import_furnace(store: Store, actor: str, raw: Any, index: int) -> None:
    row = _row(
        raw,
        "furnaces",
        index,
        {"code", "name", "kind", "capacity_g", "status", "lining_heats", "lining_limit"},
    )
    furnace = furnaces.create_furnace(
        store,
        actor,
        _text(row, "code"),
        _text(row, "name"),
        _text(row, "kind"),
        _int(row, "capacity_g"),
        _opt_int(row, "lining_limit"),
    )
    # Status and lining wear are recorded state being restored, not a new
    # transition, so they are set directly and audited as an import.
    status = specs.check_member(
        _opt_text(row, "status") or "available", specs.FURNACE_STATUSES, "status"
    )
    lining = _int(row, "lining_heats") if "lining_heats" in row else 0
    if lining < 0:
        raise ValidationError("lining_heats must not be negative")
    store.conn.execute(
        "UPDATE furnaces SET status = ?, lining_heats = ? WHERE id = ?",
        (status, lining, furnace["id"]),
    )
    store.audit(actor, "import", "furnace", furnace["code"], f"status={status} lining={lining}")


def _import_order(store: Store, actor: str, raw: Any, index: int) -> None:
    row = _row(
        raw,
        "orders",
        index,
        {
            "code",
            "customer_code",
            "alloy_code",
            "tooling_code",
            "part_number",
            "revision",
            "quantity",
            "casting_weight_g",
            "unit_price_cents",
            "due_date",
            "status",
        },
    )
    order = orders.create_order(
        store,
        actor,
        _text(row, "code"),
        _text(row, "customer_code"),
        _text(row, "alloy_code"),
        _text(row, "part_number"),
        _int(row, "quantity"),
        _int(row, "casting_weight_g"),
        _int(row, "unit_price_cents"),
        tooling_code=_opt_text(row, "tooling_code"),
        revision=_opt_text(row, "revision") or "A",
        due_date=_opt_text(row, "due_date"),
    )
    # Recorded status is restored directly: re-running confirmation checks
    # against today's tooling state would reject valid historical orders.
    status = specs.check_member(_opt_text(row, "status") or "draft", specs.ORDER_STATUSES, "status")
    if status != "draft":
        store.conn.execute("UPDATE orders SET status = ? WHERE id = ?", (status, order["id"]))
        store.audit(actor, "import", "order", order["code"], f"status={status}")


def _import_heat_charge(
    store: Store, actor: str, heat_code: str, row: dict[str, Any], index: int
) -> None:
    """Restore a heat's charge lines, relinking each line drawn from a
    material lot. The lot's remaining mass already reflects the draw;
    only the link is restored, by the exact line just inserted."""
    charge = row.get("charge", [])
    if not isinstance(charge, list):
        raise ValidationError(f"heats[{index}].charge must be a list")
    for j, item in enumerate(charge):
        line = _row(
            item,
            f"heats[{index}].charge",
            j,
            {"kind", "description", "mass_g", "cost_cents_per_kg", "material_lot_code"},
        )
        after = heats.add_charge(
            store,
            actor,
            heat_code,
            _text(line, "kind"),
            _text(line, "description"),
            _int(line, "mass_g"),
            _int(line, "cost_cents_per_kg") if "cost_cents_per_kg" in line else 0,
        )
        lot_code = _opt_text(line, "material_lot_code")
        if lot_code:
            line_id = after["charge"][-1]["id"]
            store.conn.execute(
                "UPDATE charge_lines SET material_lot_id = ? WHERE id = ?",
                (resolve(store, "material_lot", lot_code), line_id),
            )


def _restore_heat_status(store: Store, actor: str, heat_code: str, row: dict[str, Any]) -> None:
    """Replay a recorded heat status without double-counting lining
    wear: the furnace row already carries its recorded wear."""
    status = specs.check_member(
        _opt_text(row, "status") or "planned", specs.HEAT_STATUSES, "status"
    )
    if status in ("melted", "poured"):
        heats.transition(store, actor, heat_code, "melted", count_lining=False)
    if status == "poured":
        heats.record_outcome(
            store,
            actor,
            heat_code,
            _int(row, "poured_g"),
            _int(row, "good_g"),
            _int(row, "returns_g"),
        )
    elif status == "cancelled":
        heats.transition(store, actor, heat_code, "cancelled")


def _import_heat(store: Store, actor: str, raw: Any, index: int) -> None:
    row = _row(
        raw,
        "heats",
        index,
        {
            "code",
            "furnace_code",
            "alloy_code",
            "status",
            "poured_g",
            "good_g",
            "returns_g",
            "charge",
        },
    )
    # A heat can only be created on an available furnace with an active alloy;
    # recorded heats may belong to a furnace since retired, so creation goes
    # through the domain rules only when they still hold, else the row fails
    # loudly instead of being silently rewritten.
    heat = heats.create_heat(
        store, actor, _text(row, "code"), _text(row, "furnace_code"), _text(row, "alloy_code")
    )
    _import_heat_charge(store, actor, heat["code"], row, index)
    _restore_heat_status(store, actor, heat["code"], row)


_SECTIONS: tuple[tuple[str, Callable[[Store, str, Any, int], None]], ...] = (
    ("alloys", _import_alloy),
    ("customers", _import_customer),
    ("tooling", _import_tooling),
    ("furnaces", _import_furnace),
    *COMMERCIAL_REFERENCE_SECTIONS,
    *MATERIAL_LOT_SECTIONS,
    ("orders", _import_order),
    ("heats", _import_heat),
    *PRODUCTION_SECTIONS,
    *OPERATION_SECTIONS,
    *COMMERCIAL_SECTIONS,
    *DEPTH_SECTIONS,
    *CREW_SECTIONS,
    *SAFETY_RMA_SECTIONS,
    *RETURN_SECTIONS,
    *PATTERN_SECTIONS,
    *CORE_SECTIONS,
    *CAMPAIGN_SECTIONS,
    *SPC_COUNT_COST_SECTIONS,
    *ENGINEERING_SECTIONS,
    *WAREHOUSE_SECTIONS,
    *CALIBRATION_SECTIONS,
    *SUPPLIER_QUALITY_SECTIONS,
    *TRAINING_SECTIONS,
    *DOCUMENT_SECTIONS,
    *ENVIRONMENT_SECTIONS,
    *RECALL_SECTIONS,
    *FMEA_SECTIONS,
    *PACKAGING_SECTIONS,
    *INTERNAL_AUDIT_SECTIONS,
    *MSA_SECTIONS,
    *PPAP_SECTIONS,
    *COMPLAINT_SECTIONS,
    *LPA_SECTIONS,
    *APQP_SECTIONS,
    *QUALITY_COST_SECTIONS,
    *ENERGY_MGMT_SECTIONS,
    *SUPPLIER_DEV_SECTIONS,
    *PLANNING_SECTIONS,
    *CAPACITY_SECTIONS,
    *SCORECARD_SECTIONS,
    *WARRANTY_SECTIONS,
    *CONTAINMENT_SECTIONS,
    *OEE_SECTIONS,
    *LPA_SCHEDULING_SECTIONS,
    *HEAT_TREATMENT_SECTIONS,
    *REFRACTORY_SECTIONS,
    *VALIDATION_SECTIONS,
    *HANDOVER_SECTIONS,
    *CARBON_SECTIONS,
    *AGREEMENT_SECTIONS,
    *UNCERTAINTY_SECTIONS,
    *LINE_SECTIONS,
    *SUPPLIER_PPAP_SECTIONS,
    *CHARACTERISTIC_SECTIONS,
    *REQUIREMENT_SECTIONS,
    *FAI_SECTIONS,
    *EIGHT_D_SECTIONS,
    *CLAIM_SECTIONS,
    *DEVIATION_SECTIONS,
    *SWITCHING_SECTIONS,
    *TRIAL_SECTIONS,
    *LOCATION_SECTIONS,
    *TREATMENT_SECTIONS,
    *WELD_SECTIONS,
    *GROWTH_SECTIONS,
    *PLANT_SECTIONS,
    *CUSTOMER_SECTIONS,
)


def import_bundle(store: Store, actor: str | None, bundle: Any) -> dict[str, Any]:
    """Import a bundle in one transaction, savepoint per row. Returns counts
    and per-row errors; the caller maps any error to the partial exit code.

    The run is recorded by bundle digest: re-importing a bundle
    that already completed is a no-op reporting the earlier run,
    so pipeline steps are safe to retry. A partial run records
    its error count and may be retried."""
    sections = validate_bundle_envelope(
        bundle, {name for name, _ in _SECTIONS}, SUPPORTED_BUNDLE_VERSIONS
    )
    digest = pipeline.bundle_digest(bundle)
    imported: dict[str, int] = {section: 0 for section, _ in _SECTIONS}
    errors: list[dict[str, Any]] = []
    with store.mutation(actor) as who:
        earlier = pipeline.completed_run(store, digest)
        if earlier is not None:
            return {
                "imported": imported,
                "errors": [],
                "partial": False,
                "duplicate_bundle": True,
                "import_run": earlier["code"],
            }
        for section, handler in _SECTIONS:
            for index, raw in enumerate(sections.get(section, [])):
                try:
                    with store.savepoint("import_row"):
                        handler(store, who, raw, index)
                except MeltmarkError as exc:
                    errors.append(
                        {"section": section, "index": index, "code": exc.code, "error": exc.message}
                    )
                else:
                    imported[section] += 1
        run = pipeline.record_run(
            store,
            who,
            digest,
            int(bundle["version"]),
            sum(imported.values()),
            len(errors),
            len(sections),
        )
    return {
        "imported": imported,
        "errors": errors,
        "partial": bool(errors),
        "duplicate_bundle": False,
        "import_run": run["code"],
    }
