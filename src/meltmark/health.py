"""Health check for operators and container healthchecks: SQLite
integrity, foreign-key violations, schema version against the migrations
this build ships, and database file permissions. Integrity, foreign-key
or schema problems are unhealthy (exit 1); loose file permissions are
degraded (reported, exit 0) because a mounted volume may legitimately
differ."""

import os
import stat
from pathlib import Path
from typing import Any

from meltmark import __version__
from meltmark.migrations import MIGRATIONS
from meltmark.store import Store


def check(store: Store, db_path: Path) -> tuple[dict[str, Any], int]:
    integrity_rows = store.rows("PRAGMA integrity_check")
    integrity = [str(next(iter(row.values()))) for row in integrity_rows]
    fk_violations = store.rows("PRAGMA foreign_key_check")
    version_row = store.one("SELECT MAX(version) AS v FROM schema_migrations")
    schema_version = version_row["v"] if version_row else None
    expected_version = MIGRATIONS[-1][0]
    tables = store.one(
        "SELECT COUNT(*) AS n FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
    )
    counts = store.one(
        "SELECT (SELECT COUNT(*) FROM orders) AS orders, "
        "(SELECT COUNT(*) FROM heats) AS heats, "
        "(SELECT COUNT(*) FROM lots) AS lots, "
        "(SELECT COUNT(*) FROM audit) AS audit_entries"
    )
    # Opening the store tightens the file to 0600; report the
    # mode found on open so loose permissions still degrade.
    mode = store.mode_before_open
    if mode is None and db_path.exists():
        mode = stat.S_IMODE(os.stat(db_path).st_mode)
    problems: list[str] = []
    if integrity != ["ok"]:
        problems.append(f"integrity_check: {'; '.join(integrity[:5])}")
    if fk_violations:
        problems.append(f"{len(fk_violations)} foreign key violation(s)")
    if schema_version != expected_version:
        problems.append(f"schema version {schema_version}, expected {expected_version}")
    warnings: list[str] = []
    if mode is not None and mode != 0o600:
        warnings.append(f"database file mode is {mode:04o}, expected 0600")
    status = "unhealthy" if problems else "degraded" if warnings else "healthy"
    payload = {
        "status": status,
        "version": __version__,
        "db": str(db_path),
        "schema_version": schema_version,
        "expected_schema_version": expected_version,
        "integrity": integrity[0] if integrity else None,
        "foreign_key_violations": len(fk_violations),
        "tables": tables["n"] if tables else None,
        "counts": counts,
        "file_mode": f"{mode:04o}" if mode is not None else None,
        "problems": problems,
        "warnings": warnings,
    }
    return payload, 1 if problems else 0
