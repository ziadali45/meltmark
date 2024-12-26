"""Advanced product quality planning: one programme per new part or
major revision, walking planning, product design, process design,
validation and launch. Each phase carries deliverables with owners
and due dates; a gate review closes a phase only when its
deliverables are complete or formally waived, and the launch phase
additionally needs every readiness item closed. Timing milestones
track planned against forecast and actual dates so slippage is a
number, not an impression."""

from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError
from meltmark.store import Rows, Store, utc_now
from meltmark.units import clean_code, clean_part_number, clean_text, parse_date


def create_programme(
    store: Store,
    actor: str | None,
    code: str,
    part_number: str,
    customer_code: str,
    title: str,
    revision: str = "",
    owner: str = "",
    sop_on: str | None = None,
) -> dict[str, Any]:
    code = clean_code(code, "programme code")
    part = clean_part_number(part_number)
    customer = clean_code(customer_code, "customer code")
    heading = clean_text(title, "programme title")
    sop = parse_date(sop_on, "start of production").isoformat() if sop_on else None
    with store.audited(actor, "create", "apqp_programme", code) as entry:
        entry.detail = f"part={part} customer={customer} sop={sop or '-'}"
        store.insert_unique(
            "INSERT INTO apqp_programmes (code, part_number, revision, customer_code, "
            "title, owner, sop_on, actor, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (code, part, revision.strip(), customer, heading, owner.strip(), sop,
             entry.actor, utc_now()),
            "apqp programme",
            code,
        )  # fmt: skip
    return get_programme(store, code)


def get_programme(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT * FROM apqp_programmes WHERE code = ?", code, "apqp programme", "programme code"
    )
    counts = store.aggregate(
        "SELECT COUNT(*) AS total, "
        "SUM(status IN ('complete', 'waived')) AS closed FROM apqp_deliverables "
        "WHERE programme_id = ?",
        (row["id"],),
    )
    return _with_counts(row, int(counts["total"]), int(counts["closed"] or 0))


def _with_counts(row: dict[str, Any], total: int, closed: int) -> dict[str, Any]:
    row["deliverables_total"] = total
    row["deliverables_closed"] = closed
    row["phase_index"] = specs.APQP_PHASES.index(row["phase"]) + 1
    return row


def list_programmes(
    store: Store,
    status: str | None = None,
    phase: str | None = None,
    customer_code: str | None = None,
) -> Rows:
    rows = store.filtered(
        "SELECT * FROM apqp_programmes",
        [
            specs.member_filter("status = ?", status, specs.APQP_STATUSES, "status"),
            specs.member_filter("phase = ?", phase, specs.APQP_PHASES, "phase"),
            ("customer_code = ?", clean_code(customer_code, "customer code")
             if customer_code else None),
        ],
        "sop_on IS NULL, sop_on, code",
    )  # fmt: skip
    counts = {
        int(c["programme_id"]): c
        for c in store.rows(
            "SELECT programme_id, COUNT(*) AS total, "
            "SUM(status IN ('complete', 'waived')) AS closed "
            "FROM apqp_deliverables GROUP BY programme_id"
        )
    }
    return [
        _with_counts(
            row,
            int(counts[row["id"]]["total"]) if row["id"] in counts else 0,
            int(counts[row["id"]]["closed"] or 0) if row["id"] in counts else 0,
        )
        for row in rows
    ]


def set_programme_status(store: Store, actor: str | None, code: str, status: str) -> dict[str, Any]:
    wanted = specs.check_member(status, specs.APQP_STATUSES, "programme status")
    with store.audited(actor, "set_status", "apqp_programme", code) as entry:
        row = get_programme(store, code)
        entry.code = row["code"]
        entry.detail = f"status={wanted}"
        specs.check_transition(
            "apqp programme", row["code"], row["status"], wanted, specs.APQP_TRANSITIONS
        )
        if wanted == "completed" and row["phase"] != "launch":
            raise ConflictError(
                f"programme {row['code']} is in {row['phase']}; only a launched programme completes"
            )
        store.conn.execute(
            "UPDATE apqp_programmes SET status = ? WHERE id = ?", (wanted, row["id"])
        )
    return get_programme(store, code)


def _programme_row(store: Store, code: str) -> dict[str, Any]:
    return store.by_code(
        "SELECT * FROM apqp_programmes WHERE code = ?", code, "apqp programme", "programme code"
    )


def add_deliverable(
    store: Store,
    actor: str | None,
    code: str,
    programme_code: str,
    phase: str,
    title: str,
    owner: str = "",
    due_on: str | None = None,
) -> dict[str, Any]:
    code = clean_code(code, "deliverable code")
    wanted_phase = specs.check_member(phase, specs.APQP_PHASES, "phase")
    heading = clean_text(title, "deliverable title")
    due = parse_date(due_on, "due date").isoformat() if due_on else None
    with store.audited(actor, "create", "apqp_deliverable", code) as entry:
        programme = _programme_row(store, programme_code)
        if programme["status"] in ("completed", "cancelled"):
            raise ConflictError(
                f"programme {programme['code']} is {programme['status']}; deliverables are closed"
            )
        entry.detail = f"programme={programme['code']} phase={wanted_phase}"
        store.insert_unique(
            "INSERT INTO apqp_deliverables (code, programme_id, phase, title, owner, "
            "due_on, actor, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (code, programme["id"], wanted_phase, heading, owner.strip(), due,
             entry.actor, utc_now()),
            "apqp deliverable",
            code,
        )  # fmt: skip
    return get_deliverable(store, code)


def get_deliverable(store: Store, code: str) -> dict[str, Any]:
    return store.by_code(
        "SELECT d.*, p.code AS programme_code FROM apqp_deliverables d "
        "JOIN apqp_programmes p ON p.id = d.programme_id WHERE d.code = ?",
        code,
        "apqp deliverable",
        "deliverable code",
    )


def list_deliverables(
    store: Store,
    programme_code: str | None = None,
    phase: str | None = None,
    status: str | None = None,
) -> Rows:
    programme_id = _programme_row(store, programme_code)["id"] if programme_code else None
    return store.filtered(
        "SELECT d.*, p.code AS programme_code FROM apqp_deliverables d "
        "JOIN apqp_programmes p ON p.id = d.programme_id",
        [
            ("d.programme_id = ?", programme_id),
            specs.member_filter("d.phase = ?", phase, specs.APQP_PHASES, "phase"),
            specs.member_filter("d.status = ?", status, specs.DELIVERABLE_STATUSES, "status"),
        ],
        "d.due_on IS NULL, d.due_on, d.code",
    )


def close_deliverable(
    store: Store,
    actor: str | None,
    code: str,
    outcome: str,
    evidence: str,
    completed_on: str | None = None,
) -> dict[str, Any]:
    """Complete or waive one deliverable; both need the evidence or the
    waiver reason on record, and a closed deliverable stays closed."""
    wanted = specs.check_member(outcome, ("complete", "waived"), "deliverable outcome")
    proof = clean_text(evidence, "deliverable evidence")
    day = parse_date(completed_on, "completed date").isoformat() if completed_on else None
    with store.audited(actor, "close", "apqp_deliverable", code) as entry:
        row = get_deliverable(store, code)
        entry.code = row["code"]
        entry.detail = f"outcome={wanted} programme={row['programme_code']}"
        if row["status"] in ("complete", "waived"):
            raise ConflictError(f"deliverable {row['code']} is already {row['status']}")
        store.conn.execute(
            "UPDATE apqp_deliverables SET status = ?, evidence = ?, "
            "completed_on = COALESCE(?, date('now')) WHERE id = ?",
            (wanted, proof, day, row["id"]),
        )
    return get_deliverable(store, code)


def start_deliverable(store: Store, actor: str | None, code: str) -> dict[str, Any]:
    with store.audited(actor, "start", "apqp_deliverable", code) as entry:
        row = get_deliverable(store, code)
        entry.code = row["code"]
        if row["status"] != "pending":
            raise ConflictError(f"deliverable {row['code']} is {row['status']}; cannot start")
        store.conn.execute(
            "UPDATE apqp_deliverables SET status = 'in_progress' WHERE id = ?", (row["id"],)
        )
    return get_deliverable(store, code)


def _open_deliverables(store: Store, programme_id: int, phase: str) -> Rows:
    return store.rows(
        "SELECT code, title, owner, due_on FROM apqp_deliverables "
        "WHERE programme_id = ? AND phase = ? AND status NOT IN ('complete', 'waived') "
        "ORDER BY code",
        (programme_id, phase),
    )


def record_gate(
    store: Store,
    actor: str | None,
    code: str,
    programme_code: str,
    decision: str,
    reviewer: str,
    reviewed_on: str | None = None,
    conditions: str = "",
) -> dict[str, Any]:
    """Gate-review the programme's current phase. Approval advances to
    the next phase and is refused while phase deliverables are open;
    a conditional approval advances only with conditions recorded; a
    rejection leaves the phase where it is. Approving launch needs
    every readiness item ready or waived as well."""
    code = clean_code(code, "gate code")
    wanted = specs.check_member(decision, specs.GATE_DECISIONS, "gate decision")
    judge = clean_text(reviewer, "gate reviewer")
    day = parse_date(reviewed_on, "review date").isoformat() if reviewed_on else None
    with store.audited(actor, "gate", "apqp_gate", code) as entry:
        programme = _programme_row(store, programme_code)
        if programme["status"] != "active":
            raise ConflictError(
                f"programme {programme['code']} is {programme['status']}; gates need active"
            )
        phase = programme["phase"]
        entry.detail = f"programme={programme['code']} phase={phase} decision={wanted}"
        if wanted in ("approved", "conditional"):
            open_items = _open_deliverables(store, int(programme["id"]), phase)
            if open_items:
                names = ", ".join(item["code"] for item in open_items)
                raise ConflictError(f"{phase} deliverables still open: {names}")
            if wanted == "conditional" and not conditions.strip():
                raise ConflictError("a conditional gate approval must record its conditions")
            if phase == "launch":
                open_ready = store.aggregate(
                    "SELECT COUNT(*) AS n FROM launch_readiness_items "
                    "WHERE programme_id = ? AND status = 'open'",
                    (programme["id"],),
                )
                if int(open_ready["n"]):
                    raise ConflictError(f"{open_ready['n']} launch readiness items still open")
        store.insert_unique(
            "INSERT INTO apqp_gates (code, programme_id, phase, decision, reviewer, "
            "reviewed_on, conditions, actor, created_at) "
            "VALUES (?, ?, ?, ?, ?, COALESCE(?, date('now')), ?, ?, ?)",
            (code, programme["id"], phase, wanted, judge, day, conditions.strip(),
             entry.actor, utc_now()),
            "apqp gate",
            code,
        )  # fmt: skip
        if wanted in ("approved", "conditional"):
            index = specs.APQP_PHASES.index(phase)
            if index + 1 < len(specs.APQP_PHASES):
                store.conn.execute(
                    "UPDATE apqp_programmes SET phase = ? WHERE id = ?",
                    (specs.APQP_PHASES[index + 1], programme["id"]),
                )
    return get_gate(store, code)


def get_gate(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT g.*, p.code AS programme_code, p.phase AS programme_phase "
        "FROM apqp_gates g JOIN apqp_programmes p ON p.id = g.programme_id "
        "WHERE g.code = ?",
        code,
        "apqp gate",
        "gate code",
    )
    return row


def add_milestone(
    store: Store,
    actor: str | None,
    code: str,
    programme_code: str,
    title: str,
    planned_on: str,
    forecast_on: str | None = None,
) -> dict[str, Any]:
    code = clean_code(code, "milestone code")
    heading = clean_text(title, "milestone title")
    planned = parse_date(planned_on, "planned date").isoformat()
    forecast = parse_date(forecast_on, "forecast date").isoformat() if forecast_on else None
    with store.audited(actor, "create", "apqp_milestone", code) as entry:
        programme = _programme_row(store, programme_code)
        entry.detail = f"programme={programme['code']} planned={planned}"
        store.insert_unique(
            "INSERT INTO apqp_milestones (code, programme_id, title, planned_on, "
            "forecast_on, actor, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (code, programme["id"], heading, planned, forecast, entry.actor, utc_now()),
            "apqp milestone",
            code,
        )
    return get_milestone(store, code)


def _slippage(row: dict[str, Any]) -> dict[str, Any]:
    planned = parse_date(row["planned_on"], "planned date")
    judged = row["actual_on"] or row["forecast_on"]
    row["slippage_days"] = (parse_date(judged, "milestone date") - planned).days if judged else None
    return row


def get_milestone(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT m.*, p.code AS programme_code FROM apqp_milestones m "
        "JOIN apqp_programmes p ON p.id = m.programme_id WHERE m.code = ?",
        code,
        "apqp milestone",
        "milestone code",
    )
    return _slippage(row)


def reforecast_milestone(
    store: Store, actor: str | None, code: str, forecast_on: str
) -> dict[str, Any]:
    forecast = parse_date(forecast_on, "forecast date").isoformat()
    with store.audited(actor, "reforecast", "apqp_milestone", code) as entry:
        row = get_milestone(store, code)
        entry.code = row["code"]
        entry.detail = f"forecast={forecast} planned={row['planned_on']}"
        if row["actual_on"]:
            raise ConflictError(f"milestone {row['code']} already landed {row['actual_on']}")
        store.conn.execute(
            "UPDATE apqp_milestones SET forecast_on = ? WHERE id = ?", (forecast, row["id"])
        )
    return get_milestone(store, code)


def complete_milestone(
    store: Store, actor: str | None, code: str, actual_on: str | None = None
) -> dict[str, Any]:
    actual = parse_date(actual_on, "actual date").isoformat() if actual_on else None
    with store.audited(actor, "complete", "apqp_milestone", code) as entry:
        row = get_milestone(store, code)
        entry.code = row["code"]
        if row["actual_on"]:
            raise ConflictError(f"milestone {row['code']} already landed {row['actual_on']}")
        store.conn.execute(
            "UPDATE apqp_milestones SET actual_on = COALESCE(?, date('now')) WHERE id = ?",
            (actual, row["id"]),
        )
        entry.detail = f"planned={row['planned_on']}"
    return get_milestone(store, code)


def list_milestones(store: Store, programme_code: str | None = None) -> Rows:
    programme_id = _programme_row(store, programme_code)["id"] if programme_code else None
    rows = store.filtered(
        "SELECT m.*, p.code AS programme_code FROM apqp_milestones m "
        "JOIN apqp_programmes p ON p.id = m.programme_id",
        [("m.programme_id = ?", programme_id)],
        "m.planned_on, m.code",
    )
    return [_slippage(row) for row in rows]


def add_readiness_item(
    store: Store,
    actor: str | None,
    code: str,
    programme_code: str,
    area: str,
    title: str,
    owner: str = "",
    due_on: str | None = None,
) -> dict[str, Any]:
    code = clean_code(code, "readiness code")
    wanted_area = specs.check_member(area, specs.READINESS_AREAS, "readiness area")
    heading = clean_text(title, "readiness title")
    due = parse_date(due_on, "due date").isoformat() if due_on else None
    with store.audited(actor, "create", "launch_readiness_item", code) as entry:
        programme = _programme_row(store, programme_code)
        entry.detail = f"programme={programme['code']} area={wanted_area}"
        store.insert_unique(
            "INSERT INTO launch_readiness_items (code, programme_id, area, title, "
            "owner, due_on, actor, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (code, programme["id"], wanted_area, heading, owner.strip(), due,
             entry.actor, utc_now()),
            "launch readiness item",
            code,
        )  # fmt: skip
    return get_readiness_item(store, code)


def get_readiness_item(store: Store, code: str) -> dict[str, Any]:
    return store.by_code(
        "SELECT r.*, p.code AS programme_code FROM launch_readiness_items r "
        "JOIN apqp_programmes p ON p.id = r.programme_id WHERE r.code = ?",
        code,
        "launch readiness item",
        "readiness code",
    )


def close_readiness_item(
    store: Store,
    actor: str | None,
    code: str,
    outcome: str,
    evidence: str,
    closed_on: str | None = None,
) -> dict[str, Any]:
    wanted = specs.check_member(outcome, ("ready", "waived"), "readiness outcome")
    proof = clean_text(evidence, "readiness evidence")
    day = parse_date(closed_on, "closed date").isoformat() if closed_on else None
    with store.audited(actor, "close", "launch_readiness_item", code) as entry:
        row = get_readiness_item(store, code)
        entry.code = row["code"]
        entry.detail = f"outcome={wanted} area={row['area']}"
        if row["status"] != "open":
            raise ConflictError(f"readiness item {row['code']} is already {row['status']}")
        store.conn.execute(
            "UPDATE launch_readiness_items SET status = ?, evidence = ?, "
            "closed_on = COALESCE(?, date('now')) WHERE id = ?",
            (wanted, proof, day, row["id"]),
        )
    return get_readiness_item(store, code)


def list_readiness(
    store: Store, programme_code: str | None = None, status: str | None = None
) -> Rows:
    programme_id = _programme_row(store, programme_code)["id"] if programme_code else None
    return store.filtered(
        "SELECT r.*, p.code AS programme_code FROM launch_readiness_items r "
        "JOIN apqp_programmes p ON p.id = r.programme_id",
        [
            ("r.programme_id = ?", programme_id),
            specs.member_filter("r.status = ?", status, specs.READINESS_STATUSES, "status"),
        ],
        "r.area, r.due_on IS NULL, r.due_on, r.code",
    )


def programme_detail(store: Store, code: str) -> dict[str, Any]:
    programme = get_programme(store, code)
    phases: Rows = []
    for phase in specs.APQP_PHASES:
        counts = store.aggregate(
            "SELECT COUNT(*) AS total, SUM(status IN ('complete', 'waived')) AS closed "
            "FROM apqp_deliverables WHERE programme_id = ? AND phase = ?",
            (programme["id"], phase),
        )
        gate = store.one(
            "SELECT decision, reviewer, reviewed_on FROM apqp_gates "
            "WHERE programme_id = ? AND phase = ? ORDER BY id DESC LIMIT 1",
            (programme["id"], phase),
        )
        phases.append(
            {
                "phase": phase,
                "deliverables_total": int(counts["total"]),
                "deliverables_closed": int(counts["closed"] or 0),
                "latest_gate": gate,
                "current": phase == programme["phase"],
            }
        )
    programme["phases"] = phases
    programme["milestones"] = list_milestones(store, code)
    programme["readiness_open"] = [
        item["code"] for item in list_readiness(store, code, status="open")
    ]
    return programme


def apqp_report(store: Store, as_of: str | None = None) -> dict[str, Any]:
    day = parse_date(as_of, "as of").isoformat() if as_of else None
    today = day or store.aggregate("SELECT date('now') AS today")["today"]
    overdue = store.rows(
        "SELECT d.code, p.code AS programme_code, d.phase, d.title, d.owner, d.due_on "
        "FROM apqp_deliverables d JOIN apqp_programmes p ON p.id = d.programme_id "
        "WHERE d.status NOT IN ('complete', 'waived') AND d.due_on IS NOT NULL "
        "AND d.due_on < ? AND p.status = 'active' ORDER BY d.due_on, d.code",
        (today,),
    )
    slipping = [m for m in list_milestones(store) if (m["slippage_days"] or 0) > 0]
    by_phase = {
        row["phase"]: int(row["n"])
        for row in store.rows(
            "SELECT phase, COUNT(*) AS n FROM apqp_programmes "
            "WHERE status = 'active' GROUP BY phase"
        )
    }
    readiness_open = store.aggregate(
        "SELECT COUNT(*) AS n FROM launch_readiness_items WHERE status = 'open'"
    )
    return {
        "as_of": today,
        "active_by_phase": {phase: by_phase.get(phase, 0) for phase in specs.APQP_PHASES},
        "overdue_deliverables": overdue,
        "slipping_milestones": [
            {
                "code": m["code"],
                "programme_code": m["programme_code"],
                "slippage_days": m["slippage_days"],
            }
            for m in slipping
        ],
        "readiness_open": int(readiness_open["n"]),
        "programmes": list_programmes(store, status="active"),
    }
