import pytest

from meltmark import suppliers
from meltmark.errors import ConflictError
from meltmark.store import Store


def make_supplier(store: Store, code: str = "FERRO-CO") -> dict:
    return suppliers.create_supplier(
        store, "sam", code, "Ferro Alloys Ltd", "sales@ferro.example", 14, 30
    )


def test_supplier_lifecycle(store: Store) -> None:
    supplier = make_supplier(store)
    assert supplier["lead_time_days"] == 14
    assert supplier["payment_terms_days"] == 30
    listed = suppliers.list_suppliers(store, search="Ferro")
    assert [(row["code"], row["purchase_orders"], row["material_lots"]) for row in listed] == [
        ("FERRO-CO", 0, 0)
    ]
    assert suppliers.list_suppliers(store, search="50%") == []
    inactive = suppliers.set_supplier_status(store, "sam", "FERRO-CO", "inactive")
    assert inactive["status"] == "inactive"
    with pytest.raises(ConflictError, match="is inactive"):
        suppliers.require_active_supplier(store, "FERRO-CO")
    with pytest.raises(ConflictError, match="already inactive"):
        suppliers.set_supplier_status(store, "sam", "FERRO-CO", "inactive")
    assert suppliers.set_supplier_status(store, "sam", "FERRO-CO", "active")["status"] == "active"
