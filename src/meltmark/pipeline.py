"""Bundle pipeline lineage: every import run is recorded.

A bundle is identified by the SHA-256 of its canonical JSON.
A complete run makes re-importing the identical bundle a
no-op, so a pipeline step can be retried safely after a
crash or a duplicate delivery. A partial run is recorded
with its error count and may be retried: rows that landed
report as conflicts, rows that failed get another chance.
The run history is the lineage record an operator reads to
answer where this database's contents came from."""

import hashlib
import json
from typing import Any

from meltmark import entities, specs
from meltmark.store import Rows, Store


def bundle_digest(bundle: dict[str, Any]) -> str:
    """SHA-256 of the bundle's canonical JSON: sorted keys and
    tight separators, so formatting differences in the file
    do not change the identity of the same bundle."""
    canonical = json.dumps(bundle, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def completed_run(store: Store, digest: str) -> dict[str, Any] | None:
    """The earlier complete run of this exact bundle, if any."""
    return store.one(
        "SELECT * FROM import_runs WHERE bundle_sha256 = ? AND status = 'complete' "
        "ORDER BY id LIMIT 1",
        (digest,),
    )


def record_run(
    store: Store,
    actor: str,
    digest: str,
    bundle_version: int,
    imported_rows: int,
    error_rows: int,
    section_count: int,
) -> dict[str, Any]:
    """Record one import run inside the caller's transaction.
    The business code carries the digest prefix and a sequence
    number, so partial retries of one bundle stay distinct."""
    prior = store.aggregate(
        "SELECT COUNT(*) AS n FROM import_runs WHERE bundle_sha256 = ?", (digest,)
    )
    code = f"IMP-{digest[:12].upper()}-{int(prior['n']) + 1}"
    status = "complete" if error_rows == 0 else "partial"
    with store.audited(actor, "import_run", "import_run", code) as entry:
        entry.detail = (
            f"version={bundle_version} status={status} imported={imported_rows} errors={error_rows}"
        )
        store.insert_audited_row(
            entry,
            "import_runs",
            {
                "code": code,
                "bundle_sha256": digest,
                "bundle_version": bundle_version,
                "status": status,
                "imported_rows": imported_rows,
                "error_rows": error_rows,
                "section_count": section_count,
            },
            "import run",
            code,
        )
    return get_import_run(store, code)


def _decorate(store: Store, rows: Rows) -> Rows:
    for row in rows:
        row["digest_prefix"] = str(row["bundle_sha256"])[:12]
        row["retryable"] = row["status"] == "partial"
    return rows


get_import_run = entities.code_getter("import_runs", "import run", _decorate)
list_import_runs = entities.status_lister(
    "import_runs", specs.IMPORT_RUN_STATUSES, _decorate, "created_at, code"
)


def report(store: Store) -> dict[str, Any]:
    """Pipeline lineage at a glance: run counts by outcome,
    rows landed, and the most recent run."""
    totals = store.aggregate(
        "SELECT COUNT(*) AS runs, "
        "SUM(status = 'complete') AS complete, "
        "SUM(status = 'partial') AS partial, "
        "COALESCE(SUM(imported_rows), 0) AS imported_rows, "
        "COALESCE(SUM(error_rows), 0) AS error_rows "
        "FROM import_runs"
    )
    latest = store.one("SELECT * FROM import_runs ORDER BY id DESC LIMIT 1")
    return {
        "runs": int(totals["runs"]),
        "complete": int(totals["complete"] or 0),
        "partial": int(totals["partial"] or 0),
        "imported_rows": int(totals["imported_rows"]),
        "error_rows": int(totals["error_rows"]),
        "latest": _decorate(store, [latest])[0] if latest else None,
        "retryable": [run["code"] for run in list_import_runs(store, "partial")],
    }
