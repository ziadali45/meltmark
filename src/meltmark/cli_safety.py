"""Safety commands: incidents, permits, emissions, inspections, report.
Emissions values are decimal units parsed to exact milli-units."""

from __future__ import annotations

import argparse
from decimal import Decimal, InvalidOperation
from typing import Any

from meltmark import safety, specs
from meltmark.cli_common import Handler
from meltmark.config import Config
from meltmark.errors import ValidationError
from meltmark.store import Store


def _milli(text: str, what: str) -> int:
    try:
        value = Decimal(text.strip()) * 1000
    except InvalidOperation as exc:
        raise ValidationError(f"{what} is not a number: {text!r}") from exc
    if value != value.to_integral_value():
        raise ValidationError(f"{what} is finer than 0.001: {text!r}")
    return int(value)


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> dict[str, Handler]:
    group = sub.add_parser("safety", help="incidents, permits, emissions, inspections")
    safe = group.add_subparsers(dest="safety_command", required=True)
    incident = safe.add_parser("incident-add", help="record an incident or near miss")
    incident.add_argument("--code", required=True)
    incident.add_argument("--kind", required=True, choices=specs.INCIDENT_KINDS)
    incident.add_argument("--severity", required=True, choices=specs.INCIDENT_SEVERITIES)
    incident.add_argument("--description", required=True)
    incident.add_argument("--occurred-at")
    incident.add_argument("--location", default="")
    incident.add_argument("--employee", default="")
    incidents = safe.add_parser("incident-list", help="list incidents")
    incidents.add_argument("--status", choices=specs.INCIDENT_STATUSES)
    incidents.add_argument("--kind", choices=specs.INCIDENT_KINDS)
    update = safe.add_parser("incident-update", help="investigate or close an incident")
    update.add_argument("code")
    update.add_argument("status", choices=specs.INCIDENT_STATUSES)
    update.add_argument("--corrective-action", default="")
    permit = safe.add_parser("permit-add", help="register a permit")
    permit.add_argument("--code", required=True)
    permit.add_argument("--name", required=True)
    permit.add_argument("--kind", required=True, choices=specs.PERMIT_KINDS)
    permit.add_argument("--valid-from", required=True)
    permit.add_argument("--expires-on", required=True)
    permit.add_argument("--issuer", default="")
    permit.add_argument("--asset-kind", default="")
    permit.add_argument("--asset-code", default="")
    permits = safe.add_parser("permit-list", help="list permits with expiry states")
    permits.add_argument("--as-of")
    permits.add_argument("--kind", choices=specs.PERMIT_KINDS)
    pstatus = safe.add_parser("permit-set-status", help="suspend, revoke or reactivate a permit")
    pstatus.add_argument("code")
    pstatus.add_argument("status", choices=specs.PERMIT_STATUSES)
    emissions = safe.add_parser("emissions-add", help="record an emissions reading vs its limit")
    emissions.add_argument("--code", required=True)
    emissions.add_argument("--pollutant", required=True)
    emissions.add_argument("--measured", required=True)
    emissions.add_argument("--limit", required=True)
    emissions.add_argument("--unit", default="mg/m3")
    emissions.add_argument("--permit")
    emissions.add_argument("--taken-at")
    schedule = safe.add_parser("inspection-schedule", help="schedule a PPE/equipment inspection")
    schedule.add_argument("--code", required=True)
    schedule.add_argument("--equipment-kind", required=True, choices=specs.EQUIPMENT_KINDS)
    schedule.add_argument("--equipment", required=True)
    schedule.add_argument("--due-on", required=True)
    complete = safe.add_parser("inspection-complete", help="complete an inspection pass/fail")
    complete.add_argument("code")
    complete.add_argument("result", choices=specs.INSPECTION_RESULTS)
    complete.add_argument("--inspected-on")
    complete.add_argument("--inspector", default="")
    complete.add_argument("--notes", default="")
    inspections = safe.add_parser("inspection-list", help="list inspections, overdue flagged")
    inspections.add_argument("--as-of")
    inspections.add_argument("--overdue-only", action="store_true")
    report = safe.add_parser("report", help="safety report: incidents, permits, overdue")
    report.add_argument("--as-of")
    return {"safety": _safety}


def _safety(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    if args.safety_command == "incident-add":
        return (
            safety.record_incident(
                store,
                config.actor,
                args.code,
                args.kind,
                args.severity,
                args.description,
                occurred_at=args.occurred_at,
                location=args.location,
                employee_code=args.employee,
            ),
            0,
        )
    if args.safety_command == "incident-list":
        return {"incidents": safety.list_incidents(store, args.status, args.kind)}, 0
    if args.safety_command == "incident-update":
        return (
            safety.update_incident(
                store, config.actor, args.code, args.status, args.corrective_action
            ),
            0,
        )
    if args.safety_command == "permit-add":
        return (
            safety.create_permit(
                store,
                config.actor,
                args.code,
                args.name,
                args.kind,
                args.valid_from,
                args.expires_on,
                issuer=args.issuer,
                asset_kind=args.asset_kind,
                asset_code=args.asset_code,
            ),
            0,
        )
    if args.safety_command == "permit-list":
        return {"permits": safety.list_permits(store, args.as_of, args.kind)}, 0
    if args.safety_command == "permit-set-status":
        return safety.set_permit_status(store, config.actor, args.code, args.status), 0
    if args.safety_command == "emissions-add":
        result = safety.record_emissions(
            store,
            config.actor,
            args.code,
            args.pollutant,
            _milli(args.measured, "measured emissions"),
            _milli(args.limit, "emissions limit"),
            unit=args.unit,
            permit_code=args.permit,
            taken_at=args.taken_at,
        )
        return result, 0 if result["verdict"] == "within_limit" else 1
    if args.safety_command == "inspection-schedule":
        return (
            safety.schedule_inspection(
                store, config.actor, args.code, args.equipment_kind, args.equipment, args.due_on
            ),
            0,
        )
    if args.safety_command == "inspection-complete":
        return (
            safety.complete_inspection(
                store,
                config.actor,
                args.code,
                args.result,
                inspected_on=args.inspected_on,
                inspector=args.inspector,
                notes=args.notes,
            ),
            0,
        )
    if args.safety_command == "inspection-list":
        rows = safety.list_inspections(store, args.as_of, args.overdue_only)
        return {"inspections": rows}, 1 if any(r["overdue"] for r in rows) else 0
    return safety.safety_report(store, args.as_of), 0
