import pytest

from meltmark import alloys, customers, tooling
from meltmark.errors import ConflictError, NotFoundError, ValidationError
from meltmark.store import Store


def test_customer_round_trip(store: Store) -> None:
    created = customers.create_customer(store, "sam", "acme", "Acme Pumps", "ops@acme.example")
    assert created["code"] == "ACME"
    assert customers.list_customers(store, search="pumps")[0]["orders"] == 0
    with pytest.raises(ConflictError, match="customer code already exists"):
        customers.create_customer(store, "sam", "ACME", "again")
    with pytest.raises(NotFoundError, match="customer not found"):
        customers.get_customer(store, "NOPE")


def test_tooling_alloy_link_and_status(store: Store) -> None:
    alloys.create_alloy(store, "sam", "GJL250", "Grey iron", "iron")
    pat = tooling.create_tooling(
        store,
        "sam",
        "PAT-1",
        "pattern",
        "Pump housing",
        alloy_code="GJL250",
        cavities=2,
        material="aluminium",
    )
    assert pat["alloy_code"] == "GJL250"
    assert pat["cavities"] == 2
    with pytest.raises(NotFoundError, match="alloy not found"):
        tooling.create_tooling(store, "sam", "PAT-2", "pattern", "x", alloy_code="NOPE")
    with pytest.raises(ValidationError, match="cavities must be at least 1"):
        tooling.create_tooling(store, "sam", "PAT-2", "pattern", "x", cavities=0)
    tooling.set_status(store, "sam", "PAT-1", "maintenance")
    assert [t["code"] for t in tooling.list_tooling(store, status="maintenance")] == ["PAT-1"]
    tooling.set_status(store, "sam", "PAT-1", "retired")
    with pytest.raises(ConflictError, match="retired and cannot return"):
        tooling.set_status(store, "sam", "PAT-1", "available")
