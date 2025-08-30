"""Bundle import for customer-site sections: consignment stock
accounts and their events, restored by business code. Recorded
stock events restore as recorded; book stock is re-derived from
them, never imported as a balance. Freight sections join this
module as they are built."""

from meltmark import specs
from meltmark.bundle_rows import ACTOR_FIELD as _ACTOR
from meltmark.bundle_rows import CODE_FIELD as _CODE
from meltmark.bundle_rows import NOTES_FIELD as _NOTES
from meltmark.bundle_rows import PART_FIELD as _PART
from meltmark.bundle_rows import Handler, recorded_section

CONSIGNMENT_SECTIONS: tuple[tuple[str, Handler], ...] = (
    recorded_section(
        "consignment_accounts",
        "consignment_account",
        (
            _CODE,
            ("customer_code", "text"),
            _PART,
            ("site", "text0"),
            ("unit_price_cents", "int0"),
            ("min_quantity", "int0"),
            ("status", "member", specs.CONSIGNMENT_STATUSES, "active"),
            _NOTES,
            _ACTOR,
        ),
    ),
    recorded_section(
        "consignment_events",
        "consignment_event",
        (
            _CODE,
            ("account_id", "ref", "consignment_account", "account_code"),
            ("kind", "member", specs.CONSIGNMENT_EVENT_KINDS, None),
            ("quantity", "int"),
            ("event_on", "text"),
            ("reference", "text0"),
            _NOTES,
            _ACTOR,
        ),
    ),
)

CUSTOMER_SECTIONS: tuple[tuple[str, Handler], ...] = (*CONSIGNMENT_SECTIONS,)
