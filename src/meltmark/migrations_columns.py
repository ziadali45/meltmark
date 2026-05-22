"""Shared column fragments for append-only schema migrations.

Each fragment expands to the exact SQL text the shipped
migrations have always carried; naming it once keeps the
migration modules from repeating the same column lines.
Never change a fragment's text: that would edit every
shipped migration using it."""

ID_CODE = "id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,"
ACTOR = "actor TEXT NOT NULL, created_at TEXT NOT NULL"
NOTES_COL = "notes TEXT NOT NULL DEFAULT '',"
STATUS_OPEN_COL = "status TEXT NOT NULL DEFAULT 'open',"
NOTES_ACTOR_CREATED = (
    "notes TEXT NOT NULL DEFAULT '',\n            actor TEXT,\n            created_at TEXT NOT NULL"
)
ACTOR_CREATED = "actor TEXT,\n            created_at TEXT NOT NULL"
