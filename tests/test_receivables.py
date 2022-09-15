from meltmark import credit_notes, invoices, payments, receivables
from meltmark.store import Store
from seed import ACTOR
from test_invoices import dispatched_shipment


def ledger(store: Store) -> None:
    dispatched_shipment(store, quantity=4)
    invoices.create_invoice(store, ACTOR, "INV-1", "SH-1", quantities={"LOT-1": 1})
    invoices.issue_invoice(store, ACTOR, "INV-1", issued_at="2026-11-01", terms_days=30)
    invoices.create_invoice(store, ACTOR, "INV-2", "SH-1", quantities={"LOT-1": 3})
    invoices.issue_invoice(store, ACTOR, "INV-2", issued_at="2027-02-01", terms_days=30)
    payments.record_payment(store, ACTOR, "PAY-1", "ACME", 599, received_at="2026-12-15")
    payments.allocate_payment(store, ACTOR, "PAY-1", invoice_codes=["INV-1"])
    credit_notes.create_credit_note(
        store,
        ACTOR,
        "CN-1",
        "ACME",
        500,
        "returned casting",
        invoice_code="INV-2",
        return_ref="RMA-1",
    )
    credit_notes.apply_credit_note(store, ACTOR, "CN-1")


def test_ageing_buckets_by_days_overdue(store: Store) -> None:
    ledger(store)
    report = receivables.ageing_report(store, as_of="2027-02-15")
    (entry,) = report["customers"]
    # INV-1 due 2026-12-01, owes 4599-599; INV-2 due 2027-03-03, owes 13797-500.
    assert entry["days_61_90"] == 4_000
    assert entry["current"] == 13_297
    assert entry["total_cents"] == 17_297
    assert report["totals"]["total_cents"] == 17_297
    buckets = {row["invoice_code"]: row["bucket"] for row in entry["invoices"]}
    assert buckets == {"INV-1": "days_61_90", "INV-2": "current"}


def test_customer_statement_running_balance(store: Store) -> None:
    ledger(store)
    statement = receivables.customer_statement(store, "ACME")
    kinds = [(entry["kind"], entry["code"]) for entry in statement["entries"]]
    assert kinds[0] == ("invoice", "INV-1")
    assert ("payment", "PAY-1") in kinds
    assert ("credit_note", "CN-1") in kinds
    # 4599 + 13797 - 599 - 500
    assert statement["balance_cents"] == 17_297
    assert statement["entries"][-1]["balance_cents"] == 17_297
