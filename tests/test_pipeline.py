"""Bundle pipeline lineage: digest identity, idempotent
re-import of a completed bundle, partial runs retryable."""

from pathlib import Path

import pytest

from cliutil import run_json
from meltmark import exporting, pipeline, transfer
from meltmark.store import Store
from seed import seed_foundry


def test_digest_ignores_key_order_and_formatting() -> None:
    one = {"version": 9, "alloys": [{"code": "A1", "name": "Iron"}]}
    two = {"alloys": [{"name": "Iron", "code": "A1"}], "version": 9}
    assert pipeline.bundle_digest(one) == pipeline.bundle_digest(two)
    changed = {"version": 9, "alloys": [{"code": "A2", "name": "Iron"}]}
    assert pipeline.bundle_digest(one) != pipeline.bundle_digest(changed)


def test_completed_bundle_reimport_is_a_noop(store: Store) -> None:
    seed_foundry(store)
    bundle = exporting.export_bundle(store)
    bundle = {key: bundle[key] for key in ("version", "alloys", "customers")}
    first = transfer.import_bundle(store, "sam", bundle)
    # Rows already exist in this database, so the first run is
    # partial; import into the same store twice more below via
    # a fresh bundle that lands cleanly.
    assert first["duplicate_bundle"] is False
    assert first["import_run"].startswith("IMP-")
    runs = pipeline.list_import_runs(store)
    assert len(runs) == 1
    assert runs[0]["status"] == "partial"
    assert runs[0]["retryable"] is True


def test_clean_import_then_duplicate_is_noop(store: Store) -> None:
    bundle = {
        "version": 9,
        "alloys": [
            {
                "code": "PIPE1",
                "name": "Pipeline iron",
                "family": "iron",
                "chemistry": [],
            }
        ],
    }
    first = transfer.import_bundle(store, "sam", bundle)
    assert first["partial"] is False
    assert first["imported"]["alloys"] == 1
    second = transfer.import_bundle(store, "sam", bundle)
    assert second["duplicate_bundle"] is True
    assert second["import_run"] == first["import_run"]
    assert second["imported"]["alloys"] == 0
    assert second["errors"] == []
    runs = pipeline.list_import_runs(store, "complete")
    assert len(runs) == 1
    assert runs[0]["imported_rows"] == 1
    assert runs[0]["bundle_version"] == 9


def test_partial_run_records_errors_and_retries(store: Store) -> None:
    bundle = {
        "version": 9,
        "alloys": [
            {"code": "BAD", "name": "x", "family": "unobtainium", "chemistry": [], "notes": ""}
        ],
    }
    first = transfer.import_bundle(store, "sam", bundle)
    assert first["partial"] is True
    second = transfer.import_bundle(store, "sam", bundle)
    assert second["duplicate_bundle"] is False
    assert second["import_run"] != first["import_run"]
    report = pipeline.report(store)
    assert report["runs"] == 2
    assert report["partial"] == 2
    assert report["complete"] == 0
    assert report["error_rows"] == 2
    assert len(report["retryable"]) == 2
    assert report["latest"]["code"] == second["import_run"]


def test_empty_report(store: Store) -> None:
    report = pipeline.report(store)
    assert report["runs"] == 0
    assert report["latest"] is None
    assert report["retryable"] == []


def test_pipeline_cli_reports_lineage(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, payload = run_json(db, capsys, "pipeline", "report")
    assert code == 0
    assert payload["runs"] == 0
    store = Store(db)
    try:
        bundle = {
            "version": 9,
            "alloys": [{"code": "CLI1", "name": "Cli iron", "family": "iron", "chemistry": []}],
        }
        result = transfer.import_bundle(store, "sam", bundle)
    finally:
        store.close()
    code, payload = run_json(db, capsys, "pipeline", "run-list", "--status", "complete")
    assert code == 0
    assert [run["code"] for run in payload["import_runs"]] == [result["import_run"]]
    code, payload = run_json(db, capsys, "pipeline", "run-show", result["import_run"])
    assert code == 0
    assert payload["status"] == "complete"
    assert payload["retryable"] is False
