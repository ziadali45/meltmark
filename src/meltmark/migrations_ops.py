"""Operations schema migrations (11 onwards): purchasing,
shipments and billing. Append-only; SQL text is byte-identical to
the shipped migrations it was split from."""

from meltmark.migrations_core import CODE, CREATED

OPS_MIGRATIONS: tuple[tuple[int, str], ...] = (
    (
        11,
        f"""
        CREATE TABLE suppliers (
            id INTEGER PRIMARY KEY,
            {CODE}
            name TEXT NOT NULL,
            contact TEXT NOT NULL DEFAULT '',
            lead_time_days INTEGER NOT NULL DEFAULT 0,
            payment_terms_days INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'active',
            {CREATED}
        );
        CREATE TABLE purchase_orders (
            id INTEGER PRIMARY KEY,
            {CODE}
            supplier_id INTEGER NOT NULL REFERENCES suppliers(id),
            status TEXT NOT NULL DEFAULT 'draft',
            ordered_at TEXT,
            expected_at TEXT,
            notes TEXT NOT NULL DEFAULT '',
            {CREATED}
        );
        CREATE TABLE po_lines (
            id INTEGER PRIMARY KEY,
            po_id INTEGER NOT NULL REFERENCES purchase_orders(id),
            line_no INTEGER NOT NULL,
            kind TEXT NOT NULL,
            grade TEXT NOT NULL DEFAULT '',
            alloy_id INTEGER REFERENCES alloys(id),
            quantity_g INTEGER NOT NULL,
            received_g INTEGER NOT NULL DEFAULT 0,
            unit_cost_cents_per_kg INTEGER NOT NULL DEFAULT 0,
            delivery_date TEXT,
            UNIQUE (po_id, line_no)
        );
        CREATE TABLE goods_receipts (
            id INTEGER PRIMARY KEY,
            {CODE}
            po_line_id INTEGER NOT NULL REFERENCES po_lines(id),
            material_lot_id INTEGER NOT NULL REFERENCES material_lots(id),
            mass_g INTEGER NOT NULL,
            cert_ref TEXT NOT NULL DEFAULT '',
            received_at TEXT NOT NULL,
            actor TEXT NOT NULL,
            {CREATED}
        );
        ALTER TABLE material_lots ADD COLUMN supplier_id INTEGER REFERENCES suppliers(id);
        ALTER TABLE material_lots ADD COLUMN cert_ref TEXT NOT NULL DEFAULT '';
        """,
    ),
    (
        12,
        f"""
        CREATE TABLE shipments (
            id INTEGER PRIMARY KEY,
            {CODE}
            customer_id INTEGER NOT NULL REFERENCES customers(id),
            status TEXT NOT NULL DEFAULT 'draft',
            carrier TEXT NOT NULL DEFAULT '',
            reference TEXT NOT NULL DEFAULT '',
            dispatched_at TEXT,
            delivered_at TEXT,
            {CREATED}
        );
        CREATE TABLE shipment_lines (
            id INTEGER PRIMARY KEY,
            shipment_id INTEGER NOT NULL REFERENCES shipments(id),
            lot_id INTEGER NOT NULL REFERENCES lots(id),
            order_id INTEGER NOT NULL REFERENCES orders(id),
            quantity INTEGER NOT NULL,
            unit_weight_g INTEGER NOT NULL,
            packing_g INTEGER NOT NULL DEFAULT 0,
            UNIQUE (shipment_id, lot_id)
        );
        """,
    ),
)
