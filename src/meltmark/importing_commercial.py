"""Bundle import for commercial sections (bundle v3).

Recorded state is restored by business code without re-running the
commercial rules: an accepted quote's orders, a received purchase
order's lots and an issued invoice's balances already exist as their
own rows, so nothing is created twice."""

from meltmark import specs
from meltmark.bundle_rows import Handler, recorded_handler

# Rate cards and suppliers are reference data other sections point at;
# the rest restore after production and operations rows exist.
COMMERCIAL_REFERENCE_SECTIONS: tuple[tuple[str, Handler], ...] = (
    (
        "rate_cards",
        recorded_handler(
            "rate_cards",
            "rate_card",
            (
                ("code", "text"),
                ("name", "text"),
                ("material_cents_per_kg", "int"),
                ("energy_milli_kwh_per_kg", "int"),
                ("energy_cents_per_kwh", "int"),
                ("labour_minutes_per_unit", "int"),
                ("labour_cents_per_minute", "int"),
                ("overhead_bp", "int0"),
                ("status", "member", specs.RATE_CARD_STATUSES, "active"),
            ),
        ),
    ),
    (
        "suppliers",
        recorded_handler(
            "suppliers",
            "supplier",
            (
                ("code", "text"),
                ("name", "text"),
                ("contact", "text0"),
                ("lead_time_days", "int0"),
                ("payment_terms_days", "int0"),
                ("status", "member", specs.SUPPLIER_STATUSES, "active"),
            ),
        ),
    ),
)

COMMERCIAL_SECTIONS: tuple[tuple[str, Handler], ...] = (
    (
        "quotations",
        recorded_handler(
            "quotations",
            "quotation",
            (
                ("code", "text"),
                ("customer_id", "ref", "customer", "customer_code"),
                ("rate_card_id", "opt_ref", "rate_card", "rate_card_code"),
                ("status", "member", specs.QUOTE_STATUSES, "draft"),
                ("valid_until", "opt_text"),
                ("lead_time_days", "opt_int"),
                ("notes", "text0"),
                ("decided_at", "opt_text"),
            ),
            nested_specs=(
                (
                    "lines",
                    "quote_line",
                    "quote_id",
                    (
                        ("line_no", "int"),
                        ("part_number", "text"),
                        ("revision", "text0"),
                        ("alloy_id", "ref", "alloy", "alloy_code"),
                        ("tooling_id", "opt_ref", "tooling", "tooling_code"),
                        ("quantity", "int"),
                        ("casting_weight_g", "int"),
                        ("unit_price_cents", "int"),
                        ("tooling_charge_cents", "int0"),
                        ("lead_time_days", "opt_int"),
                        ("order_id", "opt_ref", "order", "order_code"),
                    ),
                ),
            ),
        ),
    ),
)
