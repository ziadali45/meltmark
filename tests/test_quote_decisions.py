import pytest

from meltmark import orders, quotations, quote_decisions
from meltmark.errors import ConflictError, TransitionError
from meltmark.store import Store
from seed import ACTOR
from test_quotations import add_housing_line, draft_quote


def sent_quote(store: Store) -> None:
    draft_quote(store)
    add_housing_line(store)
    quotations.add_line(store, ACTOR, "Q-1", "PH-200", "GJL250", 10, 2_000, 900)
    quote_decisions.send_quotation(store, ACTOR, "Q-1")


def test_accept_creates_confirmed_orders(store: Store) -> None:
    sent_quote(store)
    quote = quote_decisions.accept_quotation(store, ACTOR, "Q-1", as_of="2027-01-10")
    assert quote["status"] == "accepted"
    assert quote["created_orders"] == ["Q-1-1", "Q-1-2"]
    first = orders.get_order(store, "Q-1-1")
    assert first["status"] == "confirmed"
    assert first["quantity"] == 100
    assert first["unit_price_cents"] == 5_200
    assert first["due_date"] == "2027-02-19"  # line lead time 40 days
    second = orders.get_order(store, "Q-1-2")
    assert second["due_date"] == "2027-02-24"  # quotation lead time 45 days
    assert [line["order_code"] for line in quote["lines"]] == ["Q-1-1", "Q-1-2"]
    with pytest.raises(TransitionError, match="accepted -> accepted"):
        quote_decisions.accept_quotation(store, ACTOR, "Q-1", as_of="2027-01-10")


def test_send_needs_lines_and_freezes_them(store: Store) -> None:
    draft_quote(store)
    with pytest.raises(ConflictError, match="no lines to send"):
        quote_decisions.send_quotation(store, ACTOR, "Q-1")
    add_housing_line(store)
    quote_decisions.send_quotation(store, ACTOR, "Q-1")
    with pytest.raises(ConflictError, match="lines are frozen"):
        quotations.add_line(store, ACTOR, "Q-1", "PH-9", "GJL250", 1, 100, 10)


def test_reject_expire_and_overdue_sweep(store: Store) -> None:
    sent_quote(store)
    with pytest.raises(ConflictError, match="not expired"):
        quote_decisions.expire_quotation(store, ACTOR, "Q-1", as_of="2027-01-31")
    with pytest.raises(ConflictError, match="expired on 2027-01-31"):
        quote_decisions.accept_quotation(store, ACTOR, "Q-1", as_of="2027-02-01")
    swept = quote_decisions.expire_overdue(store, ACTOR, as_of="2027-02-01")
    assert swept == {"as_of": "2027-02-01", "expired": ["Q-1"]}
    assert quotations.get_quotation(store, "Q-1")["status"] == "expired"
    assert quote_decisions.expire_overdue(store, ACTOR, as_of="2027-02-02")["expired"] == []


def test_reject_and_cancel(store: Store) -> None:
    sent_quote(store)
    quote = quote_decisions.reject_quotation(store, ACTOR, "Q-1", "price too high")
    assert quote["status"] == "rejected"
    assert quote["decided_at"] is not None
    quotations.create_quotation(store, ACTOR, "Q-2", "ACME", "2027-03-01", 20)
    assert quote_decisions.cancel_quotation(store, ACTOR, "Q-2")["status"] == "cancelled"
