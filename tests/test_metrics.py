"""Prometheus exposition: stable series for every declared status,
values taken from recorded state, fresh registry per call."""

from meltmark import __version__, metrics
from meltmark.migrations import MIGRATIONS
from meltmark.store import Store


def test_exposition_on_empty_database(store: Store) -> None:
    text = metrics.exposition(store)
    assert f'meltmark_build_info{{version="{__version__}"}} 1.0' in text
    assert f"meltmark_schema_version {float(MIGRATIONS[-1][0])}" in text
    assert 'meltmark_orders{status="draft"} 0.0' in text
    assert 'meltmark_heats{status="poured"} 0.0' in text
    assert "meltmark_open_nonconformances 0.0" in text
    assert "# TYPE meltmark_orders gauge" in text


def test_exposition_counts_recorded_state(foundry: Store) -> None:
    text = metrics.exposition(foundry)
    assert 'meltmark_orders{status="confirmed"} 1.0' in text
    assert 'meltmark_heats{status="planned"} 1.0' in text
    audit_line = next(
        line for line in text.splitlines() if line.startswith("meltmark_audit_entries_total ")
    )
    assert float(audit_line.rsplit(" ", 1)[1]) > 0


def test_exposition_is_repeatable(foundry: Store) -> None:
    first = metrics.exposition(foundry)
    second = metrics.exposition(foundry)
    assert first == second
