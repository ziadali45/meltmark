"""Process validation: IQ/OQ/PQ and run-at-rate protocols whose
acceptance criteria are declared before any run is measured against
them. A run passes only when every criterion holds; approval needs a
passing run and carries an expiry, after which revalidation is due.
Measured values are integers in the criterion's declared unit."""

from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Rows, Store, utc_now
from meltmark.units import clean_code, clean_text, parse_date


def _protocol_row(store: Store, code: str) -> dict[str, Any]:
    return store.by_code(
        "SELECT * FROM validation_protocols WHERE code = ?",
        clean_code(code, "protocol code"),
        "validation protocol",
        "protocol code",
    )


def _criteria(store: Store, protocol_id: int) -> Rows:
    return store.rows(
        "SELECT code, criterion_name, criterion_kind, limit_low, limit_high, unit "
        "FROM validation_criteria WHERE protocol_id = ? ORDER BY criterion_name",
        (protocol_id,),
    )


def create_protocol(
    store: Store,
    actor: str | None,
    code: str,
    process_name: str,
    validation_kind: str,
    *,
    part_number: str = "",
    asset_code: str = "",
    supersedes_code: str = "",
) -> dict[str, Any]:
    """Open a draft protocol. Superseding names the protocol it will
    replace on approval; the old one stays approved until then."""
    kind = specs.check_member(validation_kind, specs.VALIDATION_KINDS, "validation kind")
    process = clean_text(process_name, "process name")
    supersedes = supersedes_code.strip()
    if supersedes:
        _protocol_row(store, supersedes)
    store.insert_audited(
        actor,
        "validation_protocol",
        clean_code(code, "protocol code"),
        f"{kind} {process}",
        "validation_protocols",
        {
            "code": clean_code(code, "protocol code"),
            "process_name": process,
            "validation_kind": kind,
            "part_number": part_number.strip(),
            "asset_code": asset_code.strip(),
            "supersedes_code": supersedes,
        },
        "validation protocol",
    )
    return get_protocol(store, code)


def add_criterion(
    store: Store,
    actor: str | None,
    code: str,
    protocol_code: str,
    criterion_name: str,
    criterion_kind: str,
    *,
    limit_low: int | None = None,
    limit_high: int | None = None,
    unit: str = "",
) -> dict[str, Any]:
    """Declare one acceptance criterion on a draft protocol. Criteria
    freeze once the protocol leaves draft: moving the goalposts after
    a run is exactly what validation exists to prevent."""
    protocol = _protocol_row(store, protocol_code)
    if protocol["status"] != "draft":
        raise ConflictError(
            f"protocol {protocol['code']} is {protocol['status']}; criteria are frozen"
        )
    kind = specs.check_member(criterion_kind, specs.CRITERION_KINDS, "criterion kind")
    name = clean_text(criterion_name, "criterion name")
    if kind == "min" and limit_low is None:
        raise ValidationError("a min criterion needs limit_low")
    if kind == "max" and limit_high is None:
        raise ValidationError("a max criterion needs limit_high")
    if kind in ("range", "equals") and (limit_low is None or limit_high is None):
        raise ValidationError(f"a {kind} criterion needs both limits")
    if (
        kind == "range"
        and limit_low is not None
        and limit_high is not None
        and limit_low > limit_high
    ):
        raise ValidationError("range limit_low cannot exceed limit_high")
    if kind == "equals" and limit_low != limit_high:
        raise ValidationError("an equals criterion needs equal limits")
    store.insert_audited(
        actor,
        "validation_criterion",
        clean_code(code, "criterion code"),
        f"{protocol['code']} {name} {kind}",
        "validation_criteria",
        {
            "code": clean_code(code, "criterion code"),
            "protocol_id": protocol["id"],
            "criterion_name": name,
            "criterion_kind": kind,
            "limit_low": limit_low,
            "limit_high": limit_high,
            "unit": unit.strip(),
        },
        "validation criterion",
    )
    return get_protocol(store, protocol["code"])


def get_protocol(store: Store, code: str) -> dict[str, Any]:
    protocol = _protocol_row(store, code)
    result = dict(protocol)
    result["criteria"] = _criteria(store, protocol["id"])
    result["runs"] = store.rows(
        "SELECT code, run_on, operator, result, note FROM validation_runs "
        "WHERE protocol_id = ? ORDER BY run_on, id",
        (protocol["id"],),
    )
    return result


def list_protocols(
    store: Store, process_name: str | None = None, status: str | None = None
) -> Rows:
    wanted = specs.check_member(status, specs.VALIDATION_STATUSES, "status") if status else None
    return store.filtered(
        "SELECT code, process_name, validation_kind, part_number, asset_code, "
        "status, approved_on, expires_on, approver FROM validation_protocols",
        [
            ("process_name = ?", process_name.strip() if process_name else None),
            ("status = ?", wanted),
        ],
        "process_name, validation_kind, code",
    )


def _criterion_passes(criterion: dict[str, Any], value: int) -> bool:
    kind = criterion["criterion_kind"]
    low, high = criterion["limit_low"], criterion["limit_high"]
    if kind == "min":
        return value >= int(low)
    if kind == "max":
        return value <= int(high)
    if kind == "equals":
        return value == int(low)
    return int(low) <= value <= int(high)


def record_run(
    store: Store,
    actor: str | None,
    code: str,
    protocol_code: str,
    measurements: dict[str, int],
    *,
    run_on: str | None = None,
    operator: str = "",
    note: str = "",
) -> dict[str, Any]:
    """Measure a run against every declared criterion. Missing or
    unknown measurements refuse the run outright; a failing value is
    recorded as a failed run, never edited into a pass."""
    protocol = _protocol_row(store, protocol_code)
    if protocol["status"] in ("superseded", "withdrawn"):
        raise ConflictError(f"protocol {protocol['code']} is {protocol['status']}")
    criteria = _criteria(store, protocol["id"])
    if not criteria:
        raise ValidationError(f"protocol {protocol['code']} declares no criteria")
    declared = {c["criterion_name"] for c in criteria}
    supplied = set(measurements)
    if supplied != declared:
        missing = sorted(declared - supplied)
        unknown = sorted(supplied - declared)
        raise ValidationError(
            f"measurements must cover every criterion; missing={missing} unknown={unknown}"
        )
    day = parse_date(run_on, "run on") if run_on else None
    verdicts = [
        (
            c,
            int(measurements[c["criterion_name"]]),
            _criterion_passes(c, int(measurements[c["criterion_name"]])),
        )
        for c in criteria
    ]
    result = "pass" if all(passed for _, _, passed in verdicts) else "fail"
    with store.audited(
        actor, "record_run", "validation_run", clean_code(code, "run code")
    ) as entry:
        run_id = store.insert_audited_row(
            entry,
            "validation_runs",
            {
                "code": clean_code(code, "run code"),
                "protocol_id": protocol["id"],
                "run_on": day.isoformat() if day else utc_now()[:10],
                "operator": operator.strip(),
                "result": result,
                "note": note.strip(),
            },
            "validation run",
            clean_code(code, "run code"),
        )
        for criterion, value, passed in verdicts:
            store.insert_audited_row(
                entry,
                "validation_measurements",
                {
                    "code": f"{clean_code(code, 'run code')}-{criterion['criterion_name']}",
                    "run_id": run_id,
                    "criterion_name": criterion["criterion_name"],
                    "measured_value": value,
                    "passed": 1 if passed else 0,
                },
                "validation measurement",
                clean_code(code, "run code"),
            )
        entry.detail = f"{protocol['code']} {result}"
    return {
        "code": clean_code(code, "run code"),
        "protocol_code": protocol["code"],
        "result": result,
        "measurements": [
            {
                "criterion_name": c["criterion_name"],
                "measured_value": value,
                "passed": passed,
            }
            for c, value, passed in verdicts
        ],
    }


__all__ = [
    "add_criterion",
    "create_protocol",
    "get_protocol",
    "list_protocols",
    "record_run",
]
