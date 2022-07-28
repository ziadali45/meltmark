import pytest

from meltmark import inspections, nonconformances
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from seed import ACTOR, seed_inspection_plan, seed_lot, seed_rejected_inspection


def _rejected(store: Store) -> None:
    seed_lot(store)
    seed_rejected_inspection(store)


def test_ncr_from_rejected_inspection_and_close(store: Store) -> None:
    _rejected(store)
    ncr = nonconformances.raise_ncr(
        store,
        ACTOR,
        "NCR-1",
        "LOT-1",
        "dimensional",
        "major",
        "Bore 50.25 mm against 50.10 mm max",
        inspection_code="INSP-1",
    )
    assert ncr["status"] == "open"
    assert (ncr["order_code"], ncr["heat_code"], ncr["inspection_code"]) == (
        "ORD-1",
        "H-1",
        "INSP-1",
    )
    with pytest.raises(ValidationError, match="use-as-is"):
        nonconformances.close_ncr(store, ACTOR, "NCR-1", "use_as_is")
    closed = nonconformances.close_ncr(
        store, "lee", "NCR-1", "rework", closure_note="Re-bore and re-inspect"
    )
    assert (closed["status"], closed["disposition"], closed["closed_by"]) == (
        "closed",
        "rework",
        "lee",
    )
    with pytest.raises(ConflictError, match="already closed"):
        nonconformances.close_ncr(store, ACTOR, "NCR-1", "scrap")
    assert nonconformances.list_ncrs(store, status="open") == []
    assert [n["code"] for n in nonconformances.list_ncrs(store, lot_code="LOT-1")] == ["NCR-1"]


def test_ncr_validation(store: Store) -> None:
    seed_lot(store)
    with pytest.raises(ValidationError, match="reason code"):
        nonconformances.raise_ncr(store, ACTOR, "NCR-1", "LOT-1", "bad_luck", "major", "x")
    with pytest.raises(ValidationError, match="severity"):
        nonconformances.raise_ncr(store, ACTOR, "NCR-1", "LOT-1", "crack", "huge", "x")
    seed_inspection_plan(store)
    inspections.open_inspection(store, ACTOR, "INSP-1", "LOT-1", "IP-1")
    with pytest.raises(ValidationError, match="disposition"):
        nonconformances.close_ncr(store, ACTOR, "NCR-1", "ignore")
