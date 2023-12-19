"""Prometheus metrics exposition from recorded foundry state.

The ``metrics`` command renders the text exposition format a Prometheus
scraper (or a node-exporter textfile collector) consumes: order, heat
and lot counts by status, open quality backlog, audit volume and the
schema version. A fresh registry is built per call from aggregate
queries, so the values always describe the database as it stands and
no process-global state leaks between invocations of this short-lived
CLI. Nothing is pushed anywhere; the operator decides who scrapes.
"""

from prometheus_client import CollectorRegistry, Gauge, generate_latest

from meltmark import __version__, specs
from meltmark.store import Store

# (metric name, help, table, status vocabulary) for the by-status gauges.
# Table names are closed internal constants, never caller input.
_BY_STATUS = (
    ("meltmark_orders", "Casting orders by status.", "orders", specs.ORDER_STATUSES),
    ("meltmark_heats", "Heats by status.", "heats", specs.HEAT_STATUSES),
    ("meltmark_lots", "Casting lots by status.", "lots", specs.LOT_STATUSES),
    (
        "meltmark_purchase_orders",
        "Purchase orders by status.",
        "purchase_orders",
        specs.PURCHASE_ORDER_STATUSES,
    ),
    (
        "meltmark_work_orders",
        "Maintenance work orders by status.",
        "work_orders",
        specs.WORK_ORDER_STATUSES,
    ),
)


def _status_counts(store: Store, table: str) -> dict[str, int]:
    rows = store.rows(f"SELECT status, COUNT(*) AS n FROM {table} GROUP BY status")
    return {str(row["status"]): int(row["n"]) for row in rows}


def exposition(store: Store) -> str:
    """Render current foundry state in Prometheus text exposition format.

    Every declared status is emitted, including zero counts, so a
    scraper sees a stable series set as work moves between statuses.
    """
    registry = CollectorRegistry()
    info = Gauge(
        "meltmark_build_info",
        "Build information; the value is always 1.",
        ["version"],
        registry=registry,
    )
    info.labels(version=__version__).set(1)
    schema = Gauge(
        "meltmark_schema_version",
        "Highest applied schema migration version.",
        registry=registry,
    )
    row = store.one("SELECT MAX(version) AS v FROM schema_migrations")
    schema.set(int(row["v"]) if row and row["v"] is not None else 0)
    for name, help_text, table, statuses in _BY_STATUS:
        gauge = Gauge(name, help_text, ["status"], registry=registry)
        counts = _status_counts(store, table)
        for status in statuses:
            gauge.labels(status=status).set(counts.get(status, 0))
    backlog = store.aggregate(
        "SELECT "
        "(SELECT COUNT(*) FROM nonconformances WHERE status = 'open') AS open_ncrs, "
        "(SELECT COUNT(*) FROM customer_complaints WHERE status != 'closed') "
        "AS open_complaints, "
        "(SELECT COUNT(*) FROM audit) AS audit_entries"
    )
    Gauge(
        "meltmark_open_nonconformances",
        "Nonconformance records still open.",
        registry=registry,
    ).set(int(backlog["open_ncrs"]))
    Gauge(
        "meltmark_open_complaints",
        "Customer complaints not yet closed.",
        registry=registry,
    ).set(int(backlog["open_complaints"]))
    Gauge(
        "meltmark_audit_entries_total",
        "Audit entries recorded since the database was created.",
        registry=registry,
    ).set(int(backlog["audit_entries"]))
    return generate_latest(registry).decode("utf-8")
