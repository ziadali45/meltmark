import pytest

from meltmark import rate_cards
from meltmark.errors import ConflictError, NotFoundError
from meltmark.store import Store


def make_card(store: Store, code: str = "RC-1") -> dict:
    return rate_cards.create_rate_card(
        store, "sam", code, "Standard 2026", 80, 450_000, 12, 35, 90, overhead_bp=1_000
    )


def test_rate_card_lifecycle(store: Store) -> None:
    card = make_card(store)
    assert card["status"] == "active"
    assert card["material_cents_per_kg"] == 80
    assert card["overhead_bp"] == 1_000
    listed = rate_cards.list_rate_cards(store)
    assert [(row["code"], row["quotations"]) for row in listed] == [("RC-1", 0)]
    retired = rate_cards.retire_rate_card(store, "sam", "RC-1")
    assert retired["status"] == "retired"
    with pytest.raises(ConflictError, match="already retired"):
        rate_cards.retire_rate_card(store, "sam", "RC-1")
    with pytest.raises(ConflictError, match="is retired"):
        rate_cards.require_active_rate_card(store, "RC-1")
    assert rate_cards.list_rate_cards(store, "active") == []


def test_rate_card_refuses_bad_rates(store: Store) -> None:
    with pytest.raises(ConflictError, match="already exists"):
        make_card(store)
        make_card(store)
    with pytest.raises(NotFoundError, match="rate card not found"):
        rate_cards.get_rate_card(store, "NOPE")
    with pytest.raises(ConflictError, match="exceeds 100%"):
        rate_cards.create_rate_card(store, "sam", "RC-2", "Bad", 1, 1, 1, 1, 1, overhead_bp=10_001)
