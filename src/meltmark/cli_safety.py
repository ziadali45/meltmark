"""Safety commands: incidents, permits, emissions, inspections, report.
Emissions values are decimal units parsed to exact milli-units."""

from __future__ import annotations

import argparse
from collections.abc import Callable
from typing import Any

from meltmark import safety, specs
from meltmark.cli_common import Handler, add_command, group_subparsers, ok
from meltmark.config import Config
from meltmark.store import Store
from meltmark.units import parse_milli

_Action = Callable[[Store, Config, argparse.Namespace], tuple[Any, int]]
_REQ = {"required": True}
_EMPTY = {"default": ""}


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> dict[str, Handler]:
    safe = group_subparsers(
        sub, "safety", "incidents, permits, emissions, inspections", "safety_command"
    )
    add_command(safe, "incident-add", "record an incident or near miss", ("--code", _REQ),
                ("--kind", {"required": True, "choices": specs.INCIDENT_KINDS}),
                ("--severity", {"required": True, "choices": specs.INCIDENT_SEVERITIES}),
                ("--description", _REQ), "--occurred-at",
                ("--location", _EMPTY), ("--employee", _EMPTY))  # fmt: skip
    add_command(safe, "incident-list", "list incidents",
                ("--status", {"choices": specs.INCIDENT_STATUSES}),
                ("--kind", {"choices": specs.INCIDENT_KINDS}))  # fmt: skip
    add_command(safe, "incident-update", "investigate or close an incident", "code",
                ("status", {"choices": specs.INCIDENT_STATUSES}),
                ("--corrective-action", _EMPTY))  # fmt: skip
    add_command(safe, "permit-add", "register a permit", ("--code", _REQ), ("--name", _REQ),
                ("--kind", {"required": True, "choices": specs.PERMIT_KINDS}),
                ("--valid-from", _REQ), ("--expires-on", _REQ), ("--issuer", _EMPTY),
                ("--asset-kind", _EMPTY), ("--asset-code", _EMPTY))  # fmt: skip
    add_command(safe, "permit-list", "list permits with expiry states", "--as-of",
                ("--kind", {"choices": specs.PERMIT_KINDS}))  # fmt: skip
    add_command(safe, "permit-set-status", "suspend, revoke or reactivate a permit", "code",
                ("status", {"choices": specs.PERMIT_STATUSES}))  # fmt: skip
    add_command(safe, "emissions-add", "record an emissions reading vs its limit",
                ("--code", _REQ), ("--pollutant", _REQ), ("--measured", _REQ),
                ("--limit", _REQ), ("--unit", {"default": "mg/m3"}),
                "--permit", "--taken-at")  # fmt: skip
    add_command(safe, "inspection-schedule", "schedule a PPE/equipment inspection",
                ("--code", _REQ),
                ("--equipment-kind", {"required": True, "choices": specs.EQUIPMENT_KINDS}),
                ("--equipment", _REQ), ("--due-on", _REQ))  # fmt: skip
    add_command(safe, "inspection-complete", "complete an inspection pass/fail", "code",
                ("result", {"choices": specs.INSPECTION_RESULTS}),
                "--inspected-on", ("--inspector", _EMPTY), ("--notes", _EMPTY))  # fmt: skip
    add_command(safe, "inspection-list", "list inspections, overdue flagged", "--as-of",
                ("--overdue-only", {"action": "store_true"}))  # fmt: skip
    add_command(safe, "report", "safety report: incidents, permits, overdue", "--as-of")
    return {"safety": _dispatch}


def _dispatch(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    return _ACTIONS[args.safety_command](store, config, args)


def _emissions(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    result = safety.record_emissions(
        store, config.actor, args.code, args.pollutant,
        parse_milli(args.measured, "measured emissions"),
        parse_milli(args.limit, "emissions limit"),
        unit=args.unit, permit_code=args.permit, taken_at=args.taken_at,
    )  # fmt: skip
    return result, 0 if result["verdict"] == "within_limit" else 1


def _inspections(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    rows = safety.list_inspections(store, args.as_of, args.overdue_only)
    return {"inspections": rows}, 1 if any(r["overdue"] for r in rows) else 0


_ACTIONS: dict[str, _Action] = {
    "incident-add": lambda s, c, a: ok(
        safety.record_incident(
            s,
            c.actor,
            a.code,
            a.kind,
            a.severity,
            a.description,
            occurred_at=a.occurred_at,
            location=a.location,
            employee_code=a.employee,
        )
    ),
    "incident-list": lambda s, c, a: ok({"incidents": safety.list_incidents(s, a.status, a.kind)}),
    "incident-update": lambda s, c, a: ok(
        safety.update_incident(s, c.actor, a.code, a.status, a.corrective_action)
    ),
    "permit-add": lambda s, c, a: ok(
        safety.create_permit(
            s,
            c.actor,
            a.code,
            a.name,
            a.kind,
            a.valid_from,
            a.expires_on,
            issuer=a.issuer,
            asset_kind=a.asset_kind,
            asset_code=a.asset_code,
        )
    ),
    "permit-list": lambda s, c, a: ok({"permits": safety.list_permits(s, a.as_of, a.kind)}),
    "permit-set-status": lambda s, c, a: ok(safety.set_permit_status(s, c.actor, a.code, a.status)),
    "emissions-add": _emissions,
    "inspection-schedule": lambda s, c, a: ok(
        safety.schedule_inspection(s, c.actor, a.code, a.equipment_kind, a.equipment, a.due_on)
    ),
    "inspection-complete": lambda s, c, a: ok(
        safety.complete_inspection(
            s,
            c.actor,
            a.code,
            a.result,
            inspected_on=a.inspected_on,
            inspector=a.inspector,
            notes=a.notes,
        )
    ),
    "inspection-list": _inspections,
    "report": lambda s, c, a: ok(safety.safety_report(s, a.as_of)),
}
