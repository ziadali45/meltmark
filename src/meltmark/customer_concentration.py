"""Customer concentration: how exposed the order book is to one
buyer.

Open order quantity and invoiced value are shared out by customer;
the largest share and a Herfindahl index over invoiced shares name
the concentration plainly instead of leaving it as a feeling.
"""

from typing import Any

from meltmark.store import Store


def customer_concentration(store: Store) -> dict[str, Any]:
    rows = store.rows(
        "SELECT c.code AS customer_code, c.name, "
        "(SELECT COUNT(*) FROM orders o WHERE o.customer_id = c.id "
        "AND o.status IN ('confirmed', 'in_production')) AS open_orders, "
        "(SELECT COALESCE(SUM(o.quantity), 0) FROM orders o "
        "WHERE o.customer_id = c.id "
        "AND o.status IN ('confirmed', 'in_production')) AS open_quantity, "
        "(SELECT COALESCE(SUM(i.total_cents), 0) FROM invoices i "
        "WHERE i.customer_id = c.id AND i.status != 'void') AS invoiced_cents "
        "FROM customers c ORDER BY invoiced_cents DESC, c.code"
    )
    total_invoiced = sum(int(row["invoiced_cents"]) for row in rows)
    total_open = sum(int(row["open_quantity"]) for row in rows)
    customers = []
    herfindahl = 0
    for row in rows:
        share_bp = int(row["invoiced_cents"]) * 10_000 // total_invoiced if total_invoiced else None
        if share_bp is not None:
            herfindahl += share_bp * share_bp // 10_000
        customers.append(
            {
                **row,
                "invoiced_share_bp": share_bp,
                "open_share_bp": (
                    int(row["open_quantity"]) * 10_000 // total_open if total_open else None
                ),
            }
        )
    largest = customers[0] if customers and total_invoiced else None
    return {
        "customers": customers,
        "total_invoiced_cents": total_invoiced,
        "total_open_quantity": total_open,
        "largest_customer": largest["customer_code"] if largest else None,
        "largest_share_bp": largest["invoiced_share_bp"] if largest else None,
        "herfindahl_bp": herfindahl,
        "concentrated": bool(largest and int(largest["invoiced_share_bp"] or 0) > 4000),
    }
