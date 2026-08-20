"""Shared column fragments for append-only schema migrations.

Each fragment expands to the exact SQL text the shipped
migrations have always carried; naming it once keeps the
migration modules from repeating the same column lines.
Never change a fragment's text: that would edit every
shipped migration using it. The migration sequence hash is
pinned in tests/test_store.py so a fragment edit that
changes any shipped SQL fails loudly."""

ID_CODE = "id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,"
ACTOR = "actor TEXT NOT NULL, created_at TEXT NOT NULL"
NOTES_COL = "notes TEXT NOT NULL DEFAULT '',"
STATUS_OPEN_COL = "status TEXT NOT NULL DEFAULT 'open',"
STATUS_ACTIVE = "status TEXT NOT NULL DEFAULT 'active',"
STATUS_AVAILABLE = "status TEXT NOT NULL DEFAULT 'available',"
STATUS_DRAFT = "status TEXT NOT NULL DEFAULT 'draft',"
STATUS_PLANNED = "status TEXT NOT NULL DEFAULT 'planned',"
STATUS_PENDING = "status TEXT NOT NULL DEFAULT 'pending',"
STATUS_IN_SERVICE = "status TEXT NOT NULL DEFAULT 'in_service',"
STATUS_STANDBY = "status TEXT NOT NULL DEFAULT 'standby',"
STATUS_IN_STOCK = "status TEXT NOT NULL DEFAULT 'in_stock',"
COST_CENTS = "cost_cents INTEGER NOT NULL DEFAULT 0,"
PART_NUMBER = "part_number TEXT NOT NULL,"
PART_NUMBER_DEFAULT = "part_number TEXT NOT NULL DEFAULT '',"
QUANTITY = "quantity INTEGER NOT NULL,"
CUSTOMER_ID = "customer_id INTEGER NOT NULL REFERENCES customers(id),"
SUPPLIER_ID = "supplier_id INTEGER NOT NULL REFERENCES suppliers(id),"
HEAT_ID = "heat_id INTEGER REFERENCES heats(id),"
HEAT_ID_NN = "heat_id INTEGER NOT NULL REFERENCES heats(id),"
LOT_ID_NN = "lot_id INTEGER NOT NULL REFERENCES lots(id),"
ALLOY_ID = "alloy_id INTEGER REFERENCES alloys(id),"
ALLOY_ID_NN = "alloy_id INTEGER NOT NULL REFERENCES alloys(id),"
TOOLING_ID_NN = "tooling_id INTEGER NOT NULL REFERENCES tooling(id),"
SHIPMENT_ID_NN = "shipment_id INTEGER NOT NULL REFERENCES shipments(id),"
EMPLOYEE_ID_NN = "employee_id INTEGER NOT NULL REFERENCES employees(id),"
ASSET_KIND = "asset_kind TEXT NOT NULL,"
ASSET_CODE = "asset_code TEXT NOT NULL,"
LOCATION_DEFAULT = "location TEXT NOT NULL DEFAULT '',"
AREA_DEFAULT = "area TEXT NOT NULL DEFAULT '',"
OWNER_DEFAULT = "owner TEXT NOT NULL DEFAULT '',"
UNIT_DEFAULT = "unit TEXT NOT NULL DEFAULT '',"
REFERENCE_DEFAULT = "reference TEXT NOT NULL DEFAULT '',"
NOTE_DEFAULT = "note TEXT NOT NULL DEFAULT '',"
ALLOY_CODE_DEFAULT = "alloy_code TEXT NOT NULL DEFAULT '',"
CUSTOMER_CODE_DEFAULT = "customer_code TEXT NOT NULL DEFAULT '',"
INSPECTOR_DEFAULT = "inspector TEXT NOT NULL DEFAULT '',"
TESTED_ON = "tested_on TEXT NOT NULL,"
INSPECTED_ON = "inspected_on TEXT NOT NULL,"
SURVEYED_ON = "surveyed_on TEXT NOT NULL,"
OPENED_ON = "opened_on TEXT NOT NULL,"
CONDITION = "condition TEXT NOT NULL,"
DESCRIPTION = "description TEXT NOT NULL,"
MASS_G = "mass_g INTEGER NOT NULL,"
TEMP_C = "temp_c INTEGER NOT NULL,"
NOTES_ACTOR_CREATED = (
    "notes TEXT NOT NULL DEFAULT '',\n            actor TEXT,\n            created_at TEXT NOT NULL"
)
ACTOR_CREATED = "actor TEXT,\n            created_at TEXT NOT NULL"
