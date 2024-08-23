"""Monthly order intake report."""

from meltmark import order_intake
from meltmark.store import Store


def test_empty_store(store: Store) -> None:
    assert order_intake.order_intake(store)["months"] == []


def test_seeded_intake(foundry: Store) -> None:
    months = order_intake.order_intake(foundry)["months"]
    assert len(months) == 1
    assert months[0]["castings"] == 40
