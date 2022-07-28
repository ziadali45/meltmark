import pytest

from meltmark import nonconformances, traceability, treatment_cycles
from meltmark.errors import NotFoundError, ValidationError
from meltmark.store import Store
from seed import ACTOR, schedule_cycle, seed_rejected_inspection, seed_treatment


def _full_chain(store: Store) -> None:
    seed_treatment(store)
    schedule_cycle(store)
    treatment_cycles.start_cycle(store, ACTOR, "TC-1", at="2026-12-26T08:00:00+00:00")
    treatment_cycles.complete_cycle(
        store, ACTOR, "TC-1", hardness_hb=210, at="2026-12-26T11:00:00+00:00"
    )
    seed_rejected_inspection(store)
    nonconformances.raise_ncr(
        store,
        ACTOR,
        "NCR-1",
        lot_code="LOT-1",
        reason_code="dimensional",
        severity="major",
        description="Bore oversize",
        inspection_code="INSP-1",
    )


def test_trace_by_heat_expands_whole_chain(store: Store) -> None:
    _full_chain(store)
    result = traceability.trace(store, heat_code="H-1")
    assert result["selector"] == {"heat": "H-1"}
    (heat,) = result["heats"]
    assert heat["furnace_code"] == "F1"
    assert [(p["code"], p["ladle_code"]) for p in heat["pours"]] == [("P-1", "L-1")]
    (mold,) = heat["molds"]
    assert (mold["code"], mold["order_code"], mold["alloy_code"]) == ("M-1", "ORD-1", "GJL250")
    lot = mold["lot"]
    assert (lot["code"], lot["quantity_good"]) == ("LOT-1", 4)
    assert [(i["code"], i["status"]) for i in lot["inspections"]] == [("INSP-1", "rejected")]
    assert [(n["code"], n["severity"]) for n in lot["nonconformances"]] == [("NCR-1", "major")]
    assert [(c["code"], c["hardness_hb"]) for c in lot["treatment_cycles"]] == [("TC-1", 210)]
    assert result["molds_without_heat"] == []


def test_trace_by_lot_and_order_agree(store: Store) -> None:
    _full_chain(store)
    by_lot = traceability.trace(store, lot_code="LOT-1")
    by_order = traceability.trace(store, order_code="ORD-1")
    assert by_lot["heats"][0]["code"] == by_order["heats"][0]["code"] == "H-1"
    with pytest.raises(ValidationError, match="exactly one"):
        traceability.trace(store)
    with pytest.raises(ValidationError, match="exactly one"):
        traceability.trace(store, heat_code="H-1", lot_code="LOT-1")
    with pytest.raises(NotFoundError, match="heat not found"):
        traceability.trace(store, heat_code="H-99")
