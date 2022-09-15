import pytest

from meltmark import credit_notes, invoices, nonconformances
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from seed import ACTOR
from test_invoices import dispatched_shipment


def issued_invoice(store: Store) -> dict:
    dispatched_shipment(store)
    invoices.create_invoice(store, ACTOR, "INV-1", "SH-1")
    return invoices.issue_invoice(store, ACTOR, "INV-1", issued_at="2027-01-05")


def test_credit_note_applies_to_invoice(store: Store) -> None:
    invoice = issued_invoice(store)
    nonconformances.raise_ncr(store, ACTOR, "NCR-1", "LOT-1", "porosity", "major", "voids found")
    note = credit_notes.create_credit_note(
        store,
        ACTOR,
        "CN-1",
        "ACME",
        4_599,
        "one porous casting credited",
        invoice_code="INV-1",
        ncr_code="NCR-1",
    )
    assert note["status"] == "issued"
    assert note["ncr_code"] == "NCR-1"
    applied = credit_notes.apply_credit_note(store, ACTOR, "CN-1")
    assert applied["status"] == "applied"
    refreshed = invoices.get_invoice(store, "INV-1")
    assert refreshed["credited_cents"] == 4_599
    assert refreshed["balance_cents"] == invoice["total_cents"] - 4_599
    assert refreshed["status"] == "partially_paid"
    with pytest.raises(ConflictError, match="cannot void"):
        credit_notes.void_credit_note(store, ACTOR, "CN-1")


def test_credit_note_rules(store: Store) -> None:
    issued_invoice(store)
    with pytest.raises(ValidationError, match="nonconformance or a returns"):
        credit_notes.create_credit_note(store, ACTOR, "CN-1", "ACME", 100, "goodwill")
    with pytest.raises(ConflictError, match="exceeds invoice"):
        credit_notes.create_credit_note(
            store,
            ACTOR,
            "CN-1",
            "ACME",
            999_999,
            "too much",
            invoice_code="INV-1",
            return_ref="RMA-1",
        )
    note = credit_notes.create_credit_note(
        store, ACTOR, "CN-2", "ACME", 500, "returned sample", return_ref="RMA-2"
    )
    with pytest.raises(ConflictError, match="no invoice to apply"):
        credit_notes.apply_credit_note(store, ACTOR, "CN-2")
    assert credit_notes.void_credit_note(store, ACTOR, "CN-2")["status"] == "void"
    assert [row["code"] for row in credit_notes.list_credit_notes(store, status="void")] == ["CN-2"]
    assert note["return_ref"] == "RMA-2"
