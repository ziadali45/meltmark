"""Database backup and restore. Files are created 0600 and existing files
are never overwritten, so a backup cannot be silently clobbered."""

import os
import sqlite3
from pathlib import Path
from typing import Any

from meltmark.errors import StoreError, ValidationError
from meltmark.store import Store


def backup(store: Store, destination: Path) -> dict[str, Any]:
    """Copy the database with SQLite's online backup."""
    if destination.exists():
        raise ValidationError(f"backup destination already exists: {destination}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    target = sqlite3.connect(destination)
    try:
        os.chmod(destination, 0o600)
        store.conn.backup(target)
    except sqlite3.Error as exc:
        raise StoreError(f"backup failed: {exc}") from exc
    finally:
        target.close()
    return {"path": str(destination), "bytes": destination.stat().st_size}


def restore(source: Path, destination: Path) -> dict[str, Any]:
    """Restore a backup onto a new database path. The source must be a real
    Meltmark database: opening it runs migrations and refuses unknown schema
    versions before anything is copied."""
    if not source.exists():
        raise ValidationError(f"backup source does not exist: {source}")
    if destination.exists():
        raise ValidationError(f"restore destination already exists: {destination}")
    probe = Store(source)
    try:
        counts = probe.one("SELECT COUNT(*) AS alloys FROM alloys")
    finally:
        probe.close()
    destination.parent.mkdir(parents=True, exist_ok=True)
    src = sqlite3.connect(source)
    dst = sqlite3.connect(destination)
    try:
        os.chmod(destination, 0o600)
        src.backup(dst)
    except sqlite3.Error as exc:
        raise StoreError(f"restore failed: {exc}") from exc
    finally:
        src.close()
        dst.close()
    assert counts is not None
    return {"path": str(destination), "alloys": counts["alloys"]}
