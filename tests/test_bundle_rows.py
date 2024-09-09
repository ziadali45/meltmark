"""Direct tests for bundle-row validation and recorded-state insertion:
shape checks fail loudly, references resolve by business code, and a
declared section handler restores rows with an audit entry."""

import pytest

from meltmark import bundle_rows, specs
from meltmark.errors import ConflictError, NotFoundError, ValidationError
from meltmark.store import Store
from seed import ACTOR


def test_row_shape_validation() -> None:
    assert bundle_rows.row({"code": "A"}, "alloys", 0, {"code"}) == {"code": "A"}
    with pytest.raises(ValidationError, match=r"alloys\[2\] must be an object"):
        bundle_rows.row(["A"], "alloys", 2, {"code"})
    with pytest.raises(ValidationError, match="unknown fields"):
        bundle_rows.row({"code": "A", "bogus": 1}, "alloys", 0, {"code"})


def test_scalar_field_validation() -> None:
    assert bundle_rows.text({"code": "A"}, "code") == "A"
    with pytest.raises(ValidationError, match="must be text"):
        bundle_rows.text({"code": 3}, "code")
    assert bundle_rows.integer({"n": 3}, "n") == 3
    with pytest.raises(ValidationError, match="must be an integer"):
        bundle_rows.integer({"n": True}, "n")
    with pytest.raises(ValidationError, match="must be an integer"):
        bundle_rows.integer({"n": 1.5}, "n")
    assert bundle_rows.opt_int({}, "n") is None
    assert bundle_rows.opt_text({"n": None}, "n") is None


def test_member_and_nested_validation() -> None:
    assert bundle_rows.member({}, "status", specs.ALLOY_STATUSES, "active") == "active"
    assert (
        bundle_rows.member({"status": "retired"}, "status", specs.ALLOY_STATUSES, "active")
        == "retired"
    )
    with pytest.raises(ValidationError, match="status"):
        bundle_rows.member({"status": "melted"}, "status", specs.ALLOY_STATUSES, "active")
    assert bundle_rows.nested({}, "lines", "orders", 0) == []
    with pytest.raises(ValidationError, match="must be a list"):
        bundle_rows.nested({"lines": {}}, "lines", "orders", 1)


def test_resolve_by_business_code(foundry: Store) -> None:
    assert bundle_rows.resolve(foundry, "alloy", None) is None
    alloy_id = bundle_rows.resolve(foundry, "alloy", "GJL250")
    assert alloy_id is not None and alloy_id > 0
    with pytest.raises(NotFoundError, match="alloy not found: NOPE"):
        bundle_rows.resolve(foundry, "alloy", "NOPE")


def test_recorded_handler_restores_and_audits(store: Store) -> None:
    section, handler = bundle_rows.recorded_section(
        "customers",
        "customer",
        (bundle_rows.CODE_FIELD, ("name", "text"), ("contact", "text0")),
    )
    assert section == "customers"
    with store.transaction():
        handler(store, ACTOR, {"code": "ACME", "name": "Acme Castings"}, 0)
    row = store.one("SELECT name, contact FROM customers WHERE code = 'ACME'")
    assert row == {"name": "Acme Castings", "contact": ""}
    audit = store.one("SELECT action, entity FROM audit WHERE entity_code = 'ACME'")
    assert audit == {"action": "import", "entity": "customer"}


def test_insert_recorded_conflict(store: Store) -> None:
    values = {"code": "ACME", "name": "Acme", "created_at": "2027-01-01T00:00:00+00:00"}
    with store.transaction():
        bundle_rows.insert_recorded(store, "customer", values, "ACME")
        with pytest.raises(ConflictError, match="already exists"):
            bundle_rows.insert_recorded(store, "customer", values, "ACME")
