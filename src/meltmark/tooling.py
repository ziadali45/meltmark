"""Patterns and core boxes. Tooling may be tied to one alloy; an order using
it must then be cast in that alloy."""

import sqlite3
from typing import Any

from meltmark import alloys, specs
from meltmark.errors import ConflictError, NotFoundError, ValidationError
from meltmark.store import Store, utc_now
from meltmark.units import clean_actor, clean_code, clean_text


def create_tooling(
    store: Store,
    actor: str | None,
    code: str,
    kind: str,
    name: str,
    alloy_code: str | None = None,
    cavities: int = 1,
    material: str = "other",
) -> dict[str, Any]:
    who = clean_actor(actor)
    code = clean_code(code, "tooling code")
    kind = specs.check_member(kind, specs.TOOLING_KINDS, "kind")
    name = clean_text(name, "tooling name")
    material = specs.check_member(material, specs.TOOLING_MATERIALS, "material")
    if cavities < 1:
        raise ValidationError(f"cavities must be at least 1, got {cavities}")
    with store.transaction():
        alloy_id = alloys.require_alloy(store, alloy_code)["id"] if alloy_code else None
        try:
            store.conn.execute(
                "INSERT INTO tooling (code, kind, name, alloy_id, cavities, material, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (code, kind, name, alloy_id, cavities, material, utc_now()),
            )
        except sqlite3.IntegrityError as exc:
            raise ConflictError(f"tooling code already exists: {code}") from exc
        store.audit(who, "create", "tooling", code, f"kind={kind}")
    return get_tooling(store, code)


def get_tooling(store: Store, code: str) -> dict[str, Any]:
    code = clean_code(code, "tooling code")
    row = store.one(
        "SELECT t.*, a.code AS alloy_code FROM tooling t "
        "LEFT JOIN alloys a ON a.id = t.alloy_id WHERE t.code = ?",
        (code,),
    )
    if row is None:
        raise NotFoundError(f"tooling not found: {code}")
    return row


def list_tooling(
    store: Store, kind: str | None = None, status: str | None = None
) -> list[dict[str, Any]]:
    k = specs.check_member(kind, specs.TOOLING_KINDS, "kind") if kind else None
    s = specs.check_member(status, specs.TOOLING_STATUSES, "status") if status else None
    return store.rows(
        "SELECT t.*, a.code AS alloy_code FROM tooling t "
        "LEFT JOIN alloys a ON a.id = t.alloy_id "
        "WHERE (? IS NULL OR t.kind = ?) AND (? IS NULL OR t.status = ?) ORDER BY t.code",
        (k, k, s, s),
    )


def set_status(store: Store, actor: str | None, code: str, status: str) -> dict[str, Any]:
    who = clean_actor(actor)
    status = specs.check_member(status, specs.TOOLING_STATUSES, "status")
    with store.transaction():
        tool = get_tooling(store, code)
        if tool["status"] == status:
            raise ConflictError(f"tooling {tool['code']} is already {status}")
        if tool["status"] == "retired":
            raise ConflictError(f"tooling {tool['code']} is retired and cannot return to service")
        store.conn.execute("UPDATE tooling SET status = ? WHERE id = ?", (status, tool["id"]))
        store.audit(who, "set_status", "tooling", tool["code"], f"status={status}")
    return get_tooling(store, code)
