"""JSON export. Bundles use business codes, never row ids, so a bundle can
move between databases. Import lives in transfer.py."""

from typing import Any

from meltmark.exporting_commercial import (
    billing_sections,
    commercial_reference_sections,
    purchasing_sections,
    quotation_sections,
    scheduling_sections,
    shipment_sections,
)
from meltmark.exporting_depth import (
    agreement_sections,
    characteristic_sections,
    claim_sections,
    crew_sections,
    deviation_sections,
    eight_d_sections,
    fai_sections,
    line_sections,
    location_sections,
    requirement_sections,
    safety_rma_sections,
    sand_lab_sections,
    supplier_ppap_sections,
    switching_sections,
    treatment_sections,
    trial_sections,
    uncertainty_sections,
    weld_sections,
)
from meltmark.exporting_growth import (
    declaration_sections,
    five_s_sections,
    gating_sections,
    kaizen_sections,
    lifting_sections,
    mechanical_sections,
    microstructure_sections,
    ndt_sections,
    oil_sections,
    thermal_sections,
    vibration_sections,
)
from meltmark.exporting_launch import (
    apqp_sections,
    capacity_sections,
    carbon_sections,
    containment_sections,
    energy_mgmt_sections,
    handover_sections,
    heat_treatment_sections,
    lpa_scheduling_sections,
    oee_sections,
    planning_sections,
    quality_cost_sections,
    refractory_sections,
    scorecard_sections,
    supplier_dev_sections,
    validation_sections,
    warranty_sections,
)
from meltmark.exporting_operations import material_sections, operation_sections
from meltmark.exporting_production import production_sections
from meltmark.exporting_quality import (
    calibration_sections,
    complaint_sections,
    document_sections,
    engineering_sections,
    environment_sections,
    fmea_sections,
    internal_audit_sections,
    lpa_sections,
    msa_sections,
    packaging_sections,
    ppap_sections,
    recall_sections,
    supplier_quality_sections,
    training_sections,
    warehouse_sections,
)
from meltmark.exporting_shop import (
    campaign_sections,
    core_sections,
    pattern_sections,
    spc_count_cost_sections,
)
from meltmark.store import Store

BUNDLE_VERSION = 9
# Version 1 bundles (reference data, orders, heats), version 2 bundles
# (production, inventory, operations), version 3 bundles (commercial),
# version 4 bundles (sand, lab, crew, safety, returns), version 5
# bundles (shop depth) and version 6 bundles (quality-system sections)
# still import; sections they do not carry simply import as empty.
# Version 7 adds the launch and operations sections: APQP, cost of
# quality, energy management, supplier development, planning, capacity,
# scorecards, warranty, containment, OEE, LPA scheduling and
# heat-treatment qualification. Version 8 adds customer quality
# agreements, calibration uncertainty budgets, moulding line
# balancing and supplier PPAP linkage. Version 9 adds the growth
# sections, starting with non-destructive testing examinations.
SUPPORTED_BUNDLE_VERSIONS = (1, 2, 3, 4, 5, 6, 7, 8, 9)


def export_bundle(store: Store) -> dict[str, Any]:
    # One joined query each for alloys+chemistry and heats+charge; grouping
    # happens in Python so there is no query per row.
    alloys: list[dict[str, Any]] = []
    by_code: dict[str, dict[str, Any]] = {}
    for row in store.rows(
        "SELECT a.code, a.name, a.family, a.status, a.melt_temp_c, a.pour_temp_c, "
        "a.hardness_min_hb, a.hardness_max_hb, "
        "c.element, c.min_bp, c.max_bp, c.target_bp FROM alloys a "
        "LEFT JOIN chemistry c ON c.alloy_id = a.id ORDER BY a.code, c.element"
    ):
        alloy = by_code.get(row["code"])
        if alloy is None:
            alloy = {
                "code": row["code"],
                "name": row["name"],
                "family": row["family"],
                "status": row["status"],
                "melt_temp_c": row["melt_temp_c"],
                "pour_temp_c": row["pour_temp_c"],
                "hardness_min_hb": row["hardness_min_hb"],
                "hardness_max_hb": row["hardness_max_hb"],
                "chemistry": [],
            }
            by_code[row["code"]] = alloy
            alloys.append(alloy)
        if row["element"] is not None:
            alloy["chemistry"].append(
                {
                    "element": row["element"],
                    "min_bp": row["min_bp"],
                    "max_bp": row["max_bp"],
                    "target_bp": row["target_bp"],
                }
            )
    return {
        "version": BUNDLE_VERSION,
        "alloys": alloys,
        "customers": store.rows("SELECT code, name, contact FROM customers ORDER BY code"),
        "tooling": store.rows(
            "SELECT t.code, t.kind, t.name, a.code AS alloy_code, t.cavities, "
            "t.material, t.status FROM tooling t "
            "LEFT JOIN alloys a ON a.id = t.alloy_id ORDER BY t.code"
        ),
        "furnaces": store.rows(
            "SELECT code, name, kind, capacity_g, status, lining_heats, lining_limit "
            "FROM furnaces ORDER BY code"
        ),
        "orders": store.rows(
            "SELECT o.code, c.code AS customer_code, a.code AS alloy_code, "
            "t.code AS tooling_code, o.part_number, o.revision, o.quantity, "
            "o.casting_weight_g, o.unit_price_cents, o.due_date, o.status "
            "FROM orders o JOIN customers c ON c.id = o.customer_id "
            "JOIN alloys a ON a.id = o.alloy_id "
            "LEFT JOIN tooling t ON t.id = o.tooling_id ORDER BY o.code"
        ),
        "heats": _export_heats(store),
        **production_sections(store),
        **material_sections(store),
        **operation_sections(store),
        **commercial_reference_sections(store),
        **quotation_sections(store),
        **purchasing_sections(store),
        **shipment_sections(store),
        **billing_sections(store),
        **scheduling_sections(store),
        **sand_lab_sections(store),
        **crew_sections(store),
        **safety_rma_sections(store),
        **pattern_sections(store),
        **core_sections(store),
        **campaign_sections(store),
        **spc_count_cost_sections(store),
        **engineering_sections(store),
        **warehouse_sections(store),
        **calibration_sections(store),
        **supplier_quality_sections(store),
        **training_sections(store),
        **document_sections(store),
        **environment_sections(store),
        **recall_sections(store),
        **fmea_sections(store),
        **packaging_sections(store),
        **internal_audit_sections(store),
        **msa_sections(store),
        **ppap_sections(store),
        **complaint_sections(store),
        **lpa_sections(store),
        **apqp_sections(store),
        **quality_cost_sections(store),
        **energy_mgmt_sections(store),
        **supplier_dev_sections(store),
        **planning_sections(store),
        **capacity_sections(store),
        **scorecard_sections(store),
        **warranty_sections(store),
        **containment_sections(store),
        **oee_sections(store),
        **lpa_scheduling_sections(store),
        **heat_treatment_sections(store),
        **refractory_sections(store),
        **validation_sections(store),
        **handover_sections(store),
        **carbon_sections(store),
        **agreement_sections(store),
        **uncertainty_sections(store),
        **line_sections(store),
        **supplier_ppap_sections(store),
        **characteristic_sections(store),
        **requirement_sections(store),
        **fai_sections(store),
        **eight_d_sections(store),
        **claim_sections(store),
        **deviation_sections(store),
        **switching_sections(store),
        **trial_sections(store),
        **location_sections(store),
        **treatment_sections(store),
        **weld_sections(store),
        **ndt_sections(store),
        **mechanical_sections(store),
        **microstructure_sections(store),
        **gating_sections(store),
        **thermal_sections(store),
        **declaration_sections(store),
        **lifting_sections(store),
        **vibration_sections(store),
        **oil_sections(store),
        **kaizen_sections(store),
        **five_s_sections(store),
    }


def _export_heats(store: Store) -> list[dict[str, Any]]:
    heats: list[dict[str, Any]] = []
    by_code: dict[str, dict[str, Any]] = {}
    for row in store.rows(
        "SELECT h.code, f.code AS furnace_code, a.code AS alloy_code, h.status, "
        "h.poured_g, h.good_g, h.returns_g, c.kind, c.description, c.mass_g, "
        "c.cost_cents_per_kg, m.code AS material_lot_code FROM heats h "
        "JOIN furnaces f ON f.id = h.furnace_id JOIN alloys a ON a.id = h.alloy_id "
        "LEFT JOIN charge_lines c ON c.heat_id = h.id "
        "LEFT JOIN material_lots m ON m.id = c.material_lot_id ORDER BY h.code, c.id"
    ):
        heat = by_code.get(row["code"])
        if heat is None:
            heat = {
                "code": row["code"],
                "furnace_code": row["furnace_code"],
                "alloy_code": row["alloy_code"],
                "status": row["status"],
                "poured_g": row["poured_g"],
                "good_g": row["good_g"],
                "returns_g": row["returns_g"],
                "charge": [],
            }
            by_code[row["code"]] = heat
            heats.append(heat)
        if row["kind"] is not None:
            heat["charge"].append(
                {
                    "kind": row["kind"],
                    "description": row["description"],
                    "mass_g": row["mass_g"],
                    "cost_cents_per_kg": row["cost_cents_per_kg"],
                    "material_lot_code": row["material_lot_code"],
                }
            )
    return heats
