"""Pattern shop: the lifecycle of patterns and core boxes beyond their
existence as tooling rows — where a tool is stored, what it cost, how it
inspects, what repairs it needed, whether its dimensions still hold, how
many castings it has made, and what each casting must carry of its cost.

A failed inspection puts the tool into maintenance immediately; a tool
with an open repair cannot be recorded as used. Retirement is final and
carries a reason. Money is integer cents; dimensions integer micrometres.
"""

from typing import Any

from meltmark import molds, specs, tooling
from meltmark.errors import ConflictError, NotFoundError, ValidationError
from meltmark.store import Store, utc_now
from meltmark.units import as_of_date, clean_code, clean_text, parse_date, require_non_negative


def set_profile(
    store: Store,
    actor: str | None,
    tooling_code: str,
    storage_location: str = "",
    purchase_cost_cents: int = 0,
    expected_castings: int | None = None,
    acquired_on: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Record or replace a tool's storage and cost profile. Expected
    castings is the amortisation denominator, so it must be positive
    when declared; an undeclared life amortises over actual usage."""
    require_non_negative(purchase_cost_cents, "purchase cost")
    if expected_castings is not None and expected_castings < 1:
        raise ValidationError(f"expected castings must be at least 1, got {expected_castings}")
    acquired = parse_date(acquired_on, "acquired on").isoformat() if acquired_on else None
    with store.audited(actor, "set_profile", "tooling", tooling_code) as entry:
        tool = tooling.get_tooling(store, tooling_code)
        entry.code = tool["code"]
        entry.detail = f"location={storage_location.strip() or '-'}"
        store.conn.execute(
            "INSERT INTO tooling_profiles (tooling_id, storage_location, "
            "purchase_cost_cents, expected_castings, acquired_on, notes) "
            "VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT (tooling_id) DO UPDATE SET "
            "storage_location = excluded.storage_location, "
            "purchase_cost_cents = excluded.purchase_cost_cents, "
            "expected_castings = excluded.expected_castings, "
            "acquired_on = excluded.acquired_on, notes = excluded.notes",
            (
                tool["id"],
                storage_location.strip(),
                purchase_cost_cents,
                expected_castings,
                acquired,
                notes.strip(),
            ),
        )
    return tool_profile(store, tooling_code)


def tool_profile(store: Store, tooling_code: str) -> dict[str, Any]:
    existing = tooling.get_tooling(store, tooling_code)
    profile = store.one(
        "SELECT storage_location, purchase_cost_cents, expected_castings, "
        "acquired_on, notes FROM tooling_profiles WHERE tooling_id = ?",
        (existing["id"],),
    )
    result = dict(existing)
    result["profile"] = profile
    result["storage_location"] = profile["storage_location"] if profile else ""
    return result


def list_by_location(store: Store, location: str | None = None) -> list[dict[str, Any]]:
    """Every tool with its storage location; tools never profiled show an
    empty location rather than disappearing from the shop's view."""
    wanted = location.strip() if location else None
    return store.rows(
        "SELECT t.code, t.kind, t.name, t.status, "
        "COALESCE(p.storage_location, '') AS storage_location, "
        "COALESCE(p.purchase_cost_cents, 0) AS purchase_cost_cents "
        "FROM tooling t LEFT JOIN tooling_profiles p ON p.tooling_id = t.id "
        "WHERE (? IS NULL OR COALESCE(p.storage_location, '') = ?) "
        "ORDER BY storage_location, t.code",
        (wanted, wanted),
    )


def record_inspection(
    store: Store,
    actor: str | None,
    code: str,
    tooling_code: str,
    kind: str,
    result: str,
    inspected_on: str,
    next_due_on: str | None = None,
    inspector: str = "",
    notes: str = "",
) -> dict[str, Any]:
    """Inspect a tool. A failure moves an available tool to maintenance in
    the same transaction; a retired tool cannot be inspected back."""
    code = clean_code(code, "inspection code")
    kind = specs.check_member(kind, specs.TOOLING_INSPECTION_KINDS, "inspection kind")
    result = specs.check_member(result, specs.TOOLING_INSPECTION_RESULTS, "inspection result")
    inspected = parse_date(inspected_on, "inspected on")
    due = parse_date(next_due_on, "next due on") if next_due_on else None
    if due is not None and due <= inspected:
        raise ValidationError("next inspection due date must be after the inspection date")
    with store.audited(actor, "inspect", "tooling", tooling_code) as entry:
        tool = tooling.get_tooling(store, tooling_code)
        entry.code = tool["code"]
        entry.detail = f"{kind} {result} {code}"
        if tool["status"] == "retired":
            raise ConflictError(f"tooling {tool['code']} is retired; inspection refused")
        store.insert_unique(
            "INSERT INTO tooling_inspections (code, tooling_id, kind, result, "
            "inspected_on, next_due_on, inspector, notes, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                code,
                tool["id"],
                kind,
                result,
                inspected.isoformat(),
                due.isoformat() if due else None,
                inspector.strip(),
                notes.strip(),
                utc_now(),
            ),
            "tooling inspection",
            code,
        )
        if result == "fail" and tool["status"] == "available":
            store.conn.execute(
                "UPDATE tooling SET status = 'maintenance' WHERE id = ?", (tool["id"],)
            )
    return get_inspection(store, code)


def get_inspection(store: Store, code: str) -> dict[str, Any]:
    cleaned = clean_code(code, "inspection code")
    return store.one_or_raise(
        "SELECT i.*, t.code AS tooling_code, t.status AS tooling_status "
        "FROM tooling_inspections i JOIN tooling t ON t.id = i.tooling_id "
        "WHERE i.code = ?",
        (cleaned,),
        "tooling inspection",
        cleaned,
    )


def list_inspections(
    store: Store, tooling_code: str | None = None, result: str | None = None
) -> list[dict[str, Any]]:
    wanted_tool = clean_code(tooling_code, "tooling code") if tooling_code else None
    wanted_result = (
        specs.check_member(result, specs.TOOLING_INSPECTION_RESULTS, "inspection result")
        if result
        else None
    )
    return store.rows(
        "SELECT i.*, t.code AS tooling_code FROM tooling_inspections i "
        "JOIN tooling t ON t.id = i.tooling_id "
        "WHERE (? IS NULL OR t.code = ?) AND (? IS NULL OR i.result = ?) "
        "ORDER BY i.inspected_on, i.code",
        (wanted_tool, wanted_tool, wanted_result, wanted_result),
    )


def inspections_due(store: Store, as_of: str | None = None) -> list[dict[str, Any]]:
    """Tools whose latest inspection's next-due date has arrived, plus
    tools never inspected. One query: the latest inspection per tool is
    picked by date then id, never by scanning in Python."""
    today = as_of_date(as_of).isoformat()
    return store.rows(
        "SELECT t.code AS tooling_code, t.kind, t.status, "
        "i.code AS last_inspection_code, i.result AS last_result, "
        "i.inspected_on, i.next_due_on FROM tooling t "
        "LEFT JOIN tooling_inspections i ON i.id = ("
        "SELECT id FROM tooling_inspections WHERE tooling_id = t.id "
        "ORDER BY inspected_on DESC, id DESC LIMIT 1) "
        "WHERE t.status != 'retired' AND (i.id IS NULL OR "
        "(i.next_due_on IS NOT NULL AND i.next_due_on <= ?)) "
        "ORDER BY i.next_due_on IS NULL, i.next_due_on, t.code",
        (today,),
    )


def open_repair(
    store: Store,
    actor: str | None,
    code: str,
    tooling_code: str,
    description: str,
    started_on: str,
    cost_cents: int = 0,
    vendor: str = "",
) -> dict[str, Any]:
    """Open a repair and take the tool out of service. A tool may have
    several repairs over its life but only one open at a time, so the
    shop always knows which job is blocking it."""
    code = clean_code(code, "repair code")
    description = clean_text(description, "repair description")
    started = parse_date(started_on, "started on")
    require_non_negative(cost_cents, "repair cost")
    with store.audited(actor, "open_repair", "tooling", tooling_code) as entry:
        subject = tooling.get_tooling(store, tooling_code)
        entry.code = subject["code"]
        entry.detail = f"repair {code}"
        if subject["status"] == "retired":
            raise ConflictError(f"tooling {subject['code']} is retired; repair refused")
        blocking = store.one(
            "SELECT code FROM tooling_repairs WHERE tooling_id = ? AND status = 'open'",
            (subject["id"],),
        )
        if blocking is not None:
            raise ConflictError(
                f"tooling {subject['code']} already has open repair {blocking['code']}"
            )
        store.insert_unique(
            "INSERT INTO tooling_repairs (code, tooling_id, description, "
            "cost_cents, started_on, vendor, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                code,
                subject["id"],
                description,
                cost_cents,
                started.isoformat(),
                vendor.strip(),
                utc_now(),
            ),
            "tooling repair",
            code,
        )
        if subject["status"] == "available":
            store.conn.execute(
                "UPDATE tooling SET status = 'maintenance' WHERE id = ?", (subject["id"],)
            )
    return get_repair(store, code)


def get_repair(store: Store, code: str) -> dict[str, Any]:
    cleaned = clean_code(code, "repair code")
    return store.one_or_raise(
        "SELECT r.*, t.code AS tooling_code, t.status AS tooling_status "
        "FROM tooling_repairs r JOIN tooling t ON t.id = r.tooling_id "
        "WHERE r.code = ?",
        (cleaned,),
        "tooling repair",
        cleaned,
    )


def _require_open_repair(store: Store, code: str) -> dict[str, Any]:
    repair = get_repair(store, code)
    if repair["status"] != "open":
        raise ConflictError(f"repair {repair['code']} is {repair['status']}; final")
    return repair


def finish_repair(
    store: Store,
    actor: str | None,
    code: str,
    completed_on: str,
    final_cost_cents: int | None = None,
    return_to_service: bool = True,
) -> dict[str, Any]:
    """Complete an open repair with its final cost. Returning the tool to
    service is explicit: a repaired tool may still await inspection, so
    the caller says whether it goes back on the rack as available."""
    completed = parse_date(completed_on, "completed on")
    if final_cost_cents is not None:
        require_non_negative(final_cost_cents, "final repair cost")
    with store.audited(actor, "finish_repair", "tooling_repair", code) as entry:
        repair = _require_open_repair(store, code)
        entry.code = repair["code"]
        entry.detail = f"tool={repair['tooling_code']}"
        if completed.isoformat() < repair["started_on"]:
            raise ValidationError(
                f"repair {repair['code']} cannot complete {completed} "
                f"before it started {repair['started_on']}"
            )
        store.conn.execute(
            "UPDATE tooling_repairs SET status = 'completed', completed_on = ?, "
            "cost_cents = COALESCE(?, cost_cents) WHERE id = ?",
            (completed.isoformat(), final_cost_cents, repair["id"]),
        )
        if return_to_service and repair["tooling_status"] == "maintenance":
            store.conn.execute(
                "UPDATE tooling SET status = 'available' WHERE id = ?", (repair["tooling_id"],)
            )
    return get_repair(store, code)


def cancel_repair(store: Store, actor: str | None, code: str, reason: str) -> dict[str, Any]:
    reason = clean_text(reason, "cancellation reason")
    with store.audited(actor, "cancel_repair", "tooling_repair", code) as entry:
        repair = _require_open_repair(store, code)
        entry.code = repair["code"]
        entry.detail = reason
        store.conn.execute(
            "UPDATE tooling_repairs SET status = 'cancelled' WHERE id = ?", (repair["id"],)
        )
    return get_repair(store, code)


def list_repairs(
    store: Store, tooling_code: str | None = None, status: str | None = None
) -> list[dict[str, Any]]:
    repair_tool = clean_code(tooling_code, "tooling code") if tooling_code else None
    wanted_status = (
        specs.check_member(status, specs.TOOLING_REPAIR_STATUSES, "repair status")
        if status
        else None
    )
    return store.rows(
        "SELECT r.*, t.code AS tooling_code FROM tooling_repairs r "
        "JOIN tooling t ON t.id = r.tooling_id "
        "WHERE (? IS NULL OR t.code = ?) AND (? IS NULL OR r.status = ?) "
        "ORDER BY r.started_on, r.code",
        (repair_tool, repair_tool, wanted_status, wanted_status),
    )


def repair_cost_total(store: Store, tooling_code: str) -> dict[str, Any]:
    """Completed repair spend for one tool, aggregated in SQL; open and
    cancelled repairs carry estimates, not spend, so they stay out."""
    owner = tooling.get_tooling(store, tooling_code)
    totals = store.aggregate(
        "SELECT COUNT(*) AS completed_repairs, "
        "COALESCE(SUM(cost_cents), 0) AS repair_cost_cents "
        "FROM tooling_repairs WHERE tooling_id = ? AND status = 'completed'",
        (owner["id"],),
    )
    return {"tooling_code": owner["code"], **totals}


def define_dimension(
    store: Store,
    actor: str | None,
    tooling_code: str,
    name: str,
    nominal_um: int,
    tolerance_um: int,
) -> dict[str, Any]:
    """Declare a checked dimension on a tool: nominal plus/minus the
    tolerance, both integer micrometres. Redefining replaces the band
    for future readings; past readings keep the verdict they earned."""
    label = clean_text(name, "dimension name")
    if nominal_um <= 0:
        raise ValidationError(f"nominal dimension must be positive, got {nominal_um} um")
    if tolerance_um < 0:
        raise ValidationError(f"tolerance must not be negative, got {tolerance_um} um")
    with store.audited(actor, "define_dimension", "tooling", tooling_code) as entry:
        measured_tool = tooling.get_tooling(store, tooling_code)
        entry.code = measured_tool["code"]
        entry.detail = f"{label} {nominal_um}+/-{tolerance_um}um"
        store.conn.execute(
            "INSERT INTO tooling_dimensions (tooling_id, name, nominal_um, tolerance_um) "
            "VALUES (?, ?, ?, ?) ON CONFLICT (tooling_id, name) DO UPDATE SET "
            "nominal_um = excluded.nominal_um, tolerance_um = excluded.tolerance_um",
            (measured_tool["id"], label, nominal_um, tolerance_um),
        )
    return dimension_status(store, tooling_code, label)


def dimension_status(store: Store, tooling_code: str, name: str) -> dict[str, Any]:
    owner_tool = tooling.get_tooling(store, tooling_code)
    label = clean_text(name, "dimension name")
    row = store.one(
        "SELECT d.*, r.code AS latest_reading_code, r.measured_um AS latest_um, "
        "r.verdict AS latest_verdict, r.measured_on AS latest_on "
        "FROM tooling_dimensions d LEFT JOIN tooling_dimension_readings r ON r.id = ("
        "SELECT id FROM tooling_dimension_readings WHERE dimension_id = d.id "
        "ORDER BY measured_on DESC, id DESC LIMIT 1) "
        "WHERE d.tooling_id = ? AND d.name = ?",
        (owner_tool["id"], label),
    )
    if row is None:
        raise NotFoundError(f"dimension {label!r} not defined on tooling {owner_tool['code']}")
    row["tooling_code"] = owner_tool["code"]
    row["low_um"] = row["nominal_um"] - row["tolerance_um"]
    row["high_um"] = row["nominal_um"] + row["tolerance_um"]
    if row["latest_um"] is not None:
        row["latest_deviation_um"] = row["latest_um"] - row["nominal_um"]
    return row


def record_dimension_reading(
    store: Store,
    actor: str | None,
    code: str,
    tooling_code: str,
    name: str,
    measured_um: int,
    measured_on: str,
) -> dict[str, Any]:
    """Measure one declared dimension. The verdict is judged against the
    band in force now and stored, so later band changes never rewrite
    whether the tool passed on the day."""
    code = clean_code(code, "reading code")
    if measured_um <= 0:
        raise ValidationError(f"measured dimension must be positive, got {measured_um} um")
    measured_day = parse_date(measured_on, "measured on")
    with store.audited(actor, "measure_dimension", "tooling", tooling_code) as entry:
        status = dimension_status(store, tooling_code, name)
        entry.code = status["tooling_code"]
        deviation = measured_um - status["nominal_um"]
        verdict = "pass" if abs(deviation) <= status["tolerance_um"] else "fail"
        entry.detail = f"{status['name']} {measured_um}um {verdict}"
        store.insert_unique(
            "INSERT INTO tooling_dimension_readings "
            "(code, dimension_id, measured_um, verdict, measured_on, actor, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                code,
                status["id"],
                measured_um,
                verdict,
                measured_day.isoformat(),
                entry.actor,
                utc_now(),
            ),
            "dimension reading",
            code,
        )
    result = dimension_status(store, tooling_code, name)
    result["reading_code"] = code
    result["deviation_um"] = deviation
    result["verdict"] = verdict
    return result


def list_dimensions(store: Store, tooling_code: str) -> list[dict[str, Any]]:
    listed_tool = tooling.get_tooling(store, tooling_code)
    rows = store.rows(
        "SELECT d.*, r.measured_um AS latest_um, r.verdict AS latest_verdict, "
        "r.measured_on AS latest_on FROM tooling_dimensions d "
        "LEFT JOIN tooling_dimension_readings r ON r.id = ("
        "SELECT id FROM tooling_dimension_readings WHERE dimension_id = d.id "
        "ORDER BY measured_on DESC, id DESC LIMIT 1) "
        "WHERE d.tooling_id = ? ORDER BY d.name",
        (listed_tool["id"],),
    )
    for row in rows:
        row["tooling_code"] = listed_tool["code"]
        row["low_um"] = row["nominal_um"] - row["tolerance_um"]
        row["high_um"] = row["nominal_um"] + row["tolerance_um"]
    return rows


def record_usage(
    store: Store,
    actor: str | None,
    code: str,
    tooling_code: str,
    castings: int,
    used_on: str,
    mold_code: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Record castings made with a tool outside the mold flow (trial
    castings, work on another line). A tool in maintenance or retired
    cannot be used; the count feeds amortisation and life remaining."""
    code = clean_code(code, "usage code")
    if castings < 1:
        raise ValidationError(f"castings must be at least 1, got {castings}")
    used_day = parse_date(used_on, "used on")
    with store.audited(actor, "record_usage", "tooling", tooling_code) as entry:
        used_tool = tooling.get_tooling(store, tooling_code)
        entry.code = used_tool["code"]
        entry.detail = f"{castings} castings {code}"
        if used_tool["status"] != "available":
            raise ConflictError(
                f"tooling {used_tool['code']} is {used_tool['status']}; usage refused"
            )
        mold_id: int | None = None
        if mold_code:
            mold_id = molds.get_mold(store, mold_code)["id"]
        store.insert_unique(
            "INSERT INTO tooling_usage (code, tooling_id, mold_id, castings, "
            "used_on, actor, notes, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                code,
                used_tool["id"],
                mold_id,
                castings,
                used_day.isoformat(),
                entry.actor,
                notes.strip(),
                utc_now(),
            ),
            "tooling usage",
            code,
        )
    return usage_summary(store, tooling_code)


def usage_summary(store: Store, tooling_code: str) -> dict[str, Any]:
    """Castings credited to a tool: manual usage records plus cavities of
    molds actually poured with it as pattern, in one aggregate query.
    Prepared-but-unpoured molds have not worn the pattern yet."""
    counted_tool = tooling.get_tooling(store, tooling_code)
    totals = store.aggregate(
        "SELECT "
        "(SELECT COALESCE(SUM(castings), 0) FROM tooling_usage "
        "WHERE tooling_id = ?) AS recorded_castings, "
        "(SELECT COUNT(*) FROM tooling_usage WHERE tooling_id = ?) AS usage_records, "
        "(SELECT COALESCE(SUM(cavities), 0) FROM molds WHERE pattern_id = ? "
        "AND status IN ('poured', 'shakeout', 'closed')) AS mold_castings, "
        "(SELECT COUNT(*) FROM molds WHERE pattern_id = ?) AS molds_made",
        (counted_tool["id"], counted_tool["id"], counted_tool["id"], counted_tool["id"]),
    )
    totals["tooling_code"] = counted_tool["code"]
    totals["total_castings"] = totals["recorded_castings"] + totals["mold_castings"]
    return totals


def amortisation(store: Store, tooling_code: str) -> dict[str, Any]:
    """Cost each casting must carry: purchase plus completed repairs,
    spread over expected life when declared, else over castings made so
    far. Milli-cents keep the division exact with its remainder."""
    profiled = tool_profile(store, tooling_code)
    profile = profiled["profile"] or {}
    purchase = int(profile.get("purchase_cost_cents", 0))
    repairs = int(repair_cost_total(store, tooling_code)["repair_cost_cents"])
    usage = usage_summary(store, tooling_code)
    expected = profile.get("expected_castings")
    basis = int(expected) if expected else int(usage["total_castings"])
    total_cost = purchase + repairs
    per_casting_mc = total_cost * 1000 // basis if basis else 0
    result: dict[str, Any] = {
        "tooling_code": profiled["code"],
        "purchase_cost_cents": purchase,
        "repair_cost_cents": repairs,
        "total_cost_cents": total_cost,
        "expected_castings": expected,
        "castings_made": usage["total_castings"],
        "basis_castings": basis,
        "cost_per_casting_milli_cents": per_casting_mc,
        "cost_per_casting_remainder": (total_cost * 1000 % basis) if basis else 0,
    }
    if expected:
        result["life_used_bp"] = int(usage["total_castings"]) * 10_000 // int(expected)
        result["life_remaining_castings"] = int(expected) - int(usage["total_castings"])
    return result


def retire_tooling(
    store: Store, actor: str | None, tooling_code: str, reason: str, notes: str = ""
) -> dict[str, Any]:
    """Retire a tool with a stated reason. An open repair must be finished
    or cancelled first, so no job is left dangling on a retired tool."""
    reason = specs.check_member(reason, specs.TOOLING_RETIREMENT_REASONS, "retirement reason")
    with store.audited(actor, "retire", "tooling", tooling_code) as entry:
        retiring = tooling.get_tooling(store, tooling_code)
        entry.code = retiring["code"]
        entry.detail = f"reason={reason}" + (f" {notes.strip()}" if notes.strip() else "")
        if retiring["status"] == "retired":
            raise ConflictError(f"tooling {retiring['code']} is already retired")
        open_job = store.one(
            "SELECT code FROM tooling_repairs WHERE tooling_id = ? AND status = 'open'",
            (retiring["id"],),
        )
        if open_job is not None:
            raise ConflictError(
                f"tooling {retiring['code']} has open repair {open_job['code']}; "
                "finish or cancel it before retiring"
            )
        store.conn.execute("UPDATE tooling SET status = 'retired' WHERE id = ?", (retiring["id"],))
    result = tool_profile(store, tooling_code)
    result["retirement_reason"] = reason
    return result
