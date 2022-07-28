import pytest

from meltmark import alloys, audit
from meltmark.errors import ValidationError
from meltmark.store import Store


def test_audit_filters_and_order(store: Store) -> None:
    alloys.create_alloy(store, "sam", "GJL250", "Grey iron", "iron")
    alloys.set_status(store, "lee", "GJL250", "retired")
    rows = audit.list_audit(store)
    assert [(r["actor"], r["action"]) for r in rows] == [
        ("lee", "set_status"),
        ("sam", "create"),
    ]
    assert len(audit.list_audit(store, actor="sam")) == 1
    assert len(audit.list_audit(store, entity="alloy", entity_code="GJL250")) == 2
    assert audit.list_audit(store, entity="order") == []
    with pytest.raises(ValidationError, match="limit must be"):
        audit.list_audit(store, limit=0)
