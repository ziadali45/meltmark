"""Append-only schema migrations continuing the launch
sequence. Never edit a shipped migration; add the next
number in the plant sequence instead."""

from meltmark.migrations_columns import ASSET_KIND as _ASSET_KIND
from meltmark.migrations_columns import NOTE_DEFAULT as _NOTE_DEFAULT
from meltmark.migrations_columns import STATUS_OPEN_COL as _STATUS_OPEN_COL

_ID_CODE = "id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE,"
_ACTOR = "actor TEXT NOT NULL, created_at TEXT NOT NULL"

LAUNCH_TAIL_MIGRATIONS: tuple[tuple[int, str], ...] = (
    (
        58,
        f"""
        CREATE TABLE shift_handovers (
            {_ID_CODE}
            shift_on TEXT NOT NULL,
            outgoing_shift TEXT NOT NULL,
            incoming_shift TEXT NOT NULL,
            outgoing_lead TEXT NOT NULL DEFAULT '',
            incoming_lead TEXT NOT NULL DEFAULT '',
            {_STATUS_OPEN_COL}
            acknowledged_on TEXT, closed_on TEXT,
            {_ACTOR},
            UNIQUE (shift_on, outgoing_shift, incoming_shift));
        CREATE TABLE handover_items (
            {_ID_CODE}
            handover_id INTEGER NOT NULL REFERENCES shift_handovers(id),
            area TEXT NOT NULL, severity TEXT NOT NULL DEFAULT 'info',
            title TEXT NOT NULL, detail TEXT NOT NULL DEFAULT '',
            {_STATUS_OPEN_COL}
            carried_to_code TEXT NOT NULL DEFAULT '',
            resolution TEXT NOT NULL DEFAULT '',
            {_ACTOR});
        CREATE INDEX idx_handovers_date ON shift_handovers (shift_on, status);
        CREATE INDEX idx_handover_items_handover
            ON handover_items (handover_id, status);
        """,
    ),
    (
        59,
        f"""
        CREATE TABLE emission_factors (
            {_ID_CODE}
            {_ASSET_KIND}
            source_kind TEXT NOT NULL,
            factor_g_per_kwh INTEGER NOT NULL,
            effective_from TEXT NOT NULL,
            {_NOTE_DEFAULT}
            {_ACTOR},
            UNIQUE (asset_kind, effective_from));
        CREATE TABLE carbon_targets (
            {_ID_CODE}
            period TEXT NOT NULL UNIQUE,
            target_kg_per_tonne INTEGER NOT NULL,
            {_NOTE_DEFAULT}
            {_ACTOR});
        CREATE INDEX idx_emission_factors_source
            ON emission_factors (asset_kind, effective_from);
        """,
    ),
)
