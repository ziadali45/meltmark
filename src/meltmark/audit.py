"""Reading the audit trail. Writing happens in Store.audit, inside the same
transaction as the mutation it records."""

from typing import Any

from meltmark.errors import ValidationError
from meltmark.store import Store


def list_audit(
    store: Store,
    entity: str | None = None,
    entity_code: str | None = None,
    actor: str | None = None,
    limit: int = 100,
) -> list[dict[str, Any]]:
    if not (1 <= limit <= 10_000):
        raise ValidationError(f"limit must be 1..10000, got {limit}")
    return store.rows(
        "SELECT id, actor, action, entity, entity_code, detail, created_at FROM audit "
        "WHERE (? IS NULL OR entity = ?) AND (? IS NULL OR entity_code = ?) "
        "AND (? IS NULL OR actor = ?) ORDER BY id DESC LIMIT ?",
        (entity, entity, entity_code, entity_code, actor, actor, limit),
    )
