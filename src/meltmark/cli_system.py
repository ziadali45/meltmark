"""System commands: init, reports, audit, export/import, backup."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from meltmark import audit, backup, exporting, reports, transfer
from meltmark.cli_common import Handler
from meltmark.config import Config
from meltmark.errors import ValidationError
from meltmark.store import Store


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> dict[str, Handler]:
    sub.add_parser("init", help="create the database if needed and report its state")

    report = sub.add_parser("report", help="aggregation reports")
    report.add_subparsers(dest="report_command", required=True).add_parser(
        "summary", help="counts, open order value, yield by alloy, furnace use"
    )
    audit_parser = sub.add_parser("audit", help="audit trail")
    audit_sub = audit_parser.add_subparsers(dest="audit_command", required=True)
    alist = audit_sub.add_parser("list", help="list audit entries, newest first")
    alist.add_argument("--entity")
    alist.add_argument("--code", dest="entity_code")
    alist.add_argument("--actor-filter", dest="actor_filter")
    alist.add_argument("--limit", type=int, default=100)

    export = sub.add_parser("export", help="export a JSON bundle")
    export.add_argument("--out", help="write to this file instead of stdout")
    imp = sub.add_parser("import", help="import a JSON bundle (partial import exits 1)")
    imp.add_argument("path")
    bak = sub.add_parser("backup", help="back up the database to a new file")
    bak.add_argument("path")
    res = sub.add_parser("restore", help="restore a backup onto the --db path (must not exist)")
    res.add_argument("path")

    return {
        "init": _init,
        "report": _report,
        "audit": _audit,
        "export": _export,
        "import": _import,
        "backup": _backup,
    }


def _init(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    row = store.one("SELECT MAX(version) AS v FROM schema_migrations")
    return {"db": str(config.db_path), "schema_version": row["v"] if row else None}, 0


def _report(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    return reports.summary(store), 0


def _audit(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    rows = audit.list_audit(store, args.entity, args.entity_code, args.actor_filter, args.limit)
    return {"audit": rows}, 0


def _export(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    bundle = exporting.export_bundle(store)
    if args.out:
        Path(args.out).write_text(json.dumps(bundle, indent=2, sort_keys=True) + "\n")
        return {"path": args.out, "alloys": len(bundle["alloys"])}, 0
    return bundle, 0


def _import(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    try:
        bundle = json.loads(Path(args.path).read_text())
    except OSError as exc:
        raise ValidationError(f"cannot read import file {args.path}: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise ValidationError(f"import file is not valid JSON: {exc}") from exc
    result = transfer.import_bundle(store, config.actor, bundle)
    return result, 1 if result["partial"] else 0


def _backup(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    return backup.backup(store, Path(args.path)), 0
