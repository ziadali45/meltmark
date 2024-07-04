"""Customer concentration report."""

from meltmark import customer_concentration
from meltmark.store import Store


def test_open_order_share(foundry: Store) -> None:
    report = customer_concentration.customer_concentration(foundry)
    acme = report["customers"][0]
    assert acme["customer_code"] == "ACME"
    assert acme["open_quantity"] == 40
    assert acme["open_share_bp"] == 10_000
    assert report["concentrated"] is False
