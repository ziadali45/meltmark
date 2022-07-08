import pytest

from meltmark import alloys, customers, orders, tooling
from meltmark.errors import ConflictError, TransitionError, ValidationError
from meltmark.store import Store


def seed(store: Store) -> None:
    alloys.create_alloy(store, "sam", "GJL250", "Grey iron", "iron")
    alloys.create_alloy(store, "sam", "A356", "Aluminium", "aluminium")
    customers.create_customer(store, "sam", "ACME", "Acme Pumps")
    tooling.create_tooling(store, "sam", "PAT-1", "pattern", "Housing", alloy_code="GJL250")


def make(store: Store, code: str = "ORD-1", **kw: object) -> dict:
    args = dict(
        customer_code="ACME",
        alloy_code="GJL250",
        part_number="PH-100",
        quantity=40,
        casting_weight_g=12_500,
        unit_price_cents=4599,
    )
    args.update(kw)
    return orders.create_order(store, "sam", code, **args)  # type: ignore[arg-type]


def test_order_totals_and_lifecycle(store: Store) -> None:
    seed(store)
    order = make(store, tooling_code="PAT-1", due_date="2027-01-15")
    assert order["total_cents"] == 40 * 4599
    assert order["total_casting_g"] == 500_000
    assert order["allowed_transitions"] == ["confirmed", "cancelled"]
    for target in ("confirmed", "in_production", "completed"):
        order = orders.transition(store, "sam", "ORD-1", target)
    assert order["status"] == "completed"
    with pytest.raises(TransitionError):
        orders.transition(store, "sam", "ORD-1", "cancelled")


def test_illegal_transition_and_validation(store: Store) -> None:
    seed(store)
    make(store)
    with pytest.raises(TransitionError, match="draft -> completed"):
        orders.transition(store, "sam", "ORD-1", "completed")
    with pytest.raises(ValidationError, match="quantity must be positive"):
        make(store, "ORD-2", quantity=0)
    with pytest.raises(ValidationError, match="due date must be YYYY-MM-DD"):
        make(store, "ORD-2", due_date="15/01/2027")
    with pytest.raises(ConflictError, match="order code already exists"):
        make(store, "ORD-1")


def test_tooling_alloy_mismatch_rejected(store: Store) -> None:
    seed(store)
    with pytest.raises(ConflictError, match="tied to alloy GJL250"):
        make(store, alloy_code="A356", tooling_code="PAT-1")


def test_confirm_blocked_by_maintenance_tooling(store: Store) -> None:
    seed(store)
    make(store, tooling_code="PAT-1")
    tooling.set_status(store, "sam", "PAT-1", "maintenance")
    with pytest.raises(ConflictError, match="maintenance"):
        orders.transition(store, "sam", "ORD-1", "confirmed")
    assert orders.get_order(store, "ORD-1")["status"] == "draft"


def test_confirm_blocked_by_retired_alloy(store: Store) -> None:
    seed(store)
    make(store)
    alloys.set_status(store, "sam", "GJL250", "retired")
    with pytest.raises(ConflictError, match="retired"):
        orders.transition(store, "sam", "ORD-1", "confirmed")
