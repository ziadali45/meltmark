import pytest

from meltmark import quotations
from meltmark.errors import ConflictError, NotFoundError, ValidationError
from meltmark.store import Store
from seed import ACTOR, seed_foundry
from test_rate_cards import make_card


def draft_quote(store: Store) -> dict:
    seed_foundry(store)
    make_card(store)
    return quotations.create_quotation(
        store, ACTOR, "Q-1", "ACME", "2027-01-31", 45, rate_card_code="RC-1"
    )


def add_housing_line(store: Store) -> dict:
    return quotations.add_line(
        store,
        ACTOR,
        "Q-1",
        "PH-100",
        "GJL250",
        100,
        12_500,
        5_200,
        tooling_code="PAT-1",
        tooling_charge_cents=25_000,
        lead_time_days=40,
    )


def test_quotation_lines_and_totals(store: Store) -> None:
    quote = draft_quote(store)
    assert quote["status"] == "draft"
    assert quote["total_cents"] == 0
    quote = add_housing_line(store)
    quote = quotations.add_line(store, ACTOR, "Q-1", "PH-200", "GJL250", 10, 2_000, 900)
    assert [line["line_no"] for line in quote["lines"]] == [1, 2]
    assert quote["lines"][0]["line_total_cents"] == 100 * 5_200 + 25_000
    assert quote["lines"][0]["casting_total_g"] == 1_250_000
    assert quote["total_cents"] == 545_000 + 9_000
    assert quote["tooling_total_cents"] == 25_000
    assert quote["allowed_transitions"] == ["sent", "cancelled"]
    listed = quotations.list_quotations(store, customer_code="ACME")
    assert [(row["code"], row["lines"], row["total_cents"]) for row in listed] == [
        ("Q-1", 2, 554_000)
    ]


def test_remove_line_renumbers(store: Store) -> None:
    draft_quote(store)
    add_housing_line(store)
    quotations.add_line(store, ACTOR, "Q-1", "PH-200", "GJL250", 10, 2_000, 900)
    quotations.add_line(store, ACTOR, "Q-1", "PH-300", "GJL250", 5, 1_000, 500)
    quote = quotations.remove_line(store, ACTOR, "Q-1", 1)
    assert [(line["line_no"], line["part_number"]) for line in quote["lines"]] == [
        (1, "PH-200"),
        (2, "PH-300"),
    ]
    with pytest.raises(NotFoundError, match="has no line 9"):
        quotations.remove_line(store, ACTOR, "Q-1", 9)


def test_quotation_validation(store: Store) -> None:
    draft_quote(store)
    with pytest.raises(ValidationError, match="valid until"):
        quotations.create_quotation(store, ACTOR, "Q-2", "ACME", "next month", 10)
    with pytest.raises(ConflictError, match="already exists"):
        quotations.create_quotation(store, ACTOR, "Q-1", "ACME", "2027-02-01", 10)
    with pytest.raises(ValidationError, match="quantity must be positive"):
        quotations.add_line(store, ACTOR, "Q-1", "PH-100", "GJL250", 0, 1_000, 100)
