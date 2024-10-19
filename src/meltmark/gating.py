"""Gating system design: sprue, runner and ingate areas with casting
and gating mass, judged by derived yield and area ratios.

Yield is casting mass over poured mass in basis points. Ratios are
stated against the sprue area in milli-units so a 1 : 1.2 : 1.4
system reads exactly. A design approves only after a passed trial
pour, and approving a revision retires the previously approved
revision of the same part in the same transaction."""

from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Rows, Store, utc_now
from meltmark.units import clean_code, clean_text, date_or_today, require_positive


def create_design(
    store: Store,
    actor: str | None,
    code: str,
    part_number: str,
    system: str,
    sprue_area_mm2: int,
    runner_area_mm2: int,
    ingate_area_mm2: int,
    casting_g: int,
    gating_g: int,
    revision: str = "A",
    pour_time_s: int = 0,
    notes: str = "",
) -> dict[str, Any]:
    """Draft a gating design for one part revision."""
    cleaned = clean_code(code, "design code")
    part = clean_text(part_number, "part number")
    chosen = specs.check_member(system, specs.GATING_SYSTEMS, "gating system")
    for value, label in (
        (sprue_area_mm2, "sprue area"),
        (runner_area_mm2, "runner area"),
        (ingate_area_mm2, "ingate area"),
        (casting_g, "casting mass"),
        (gating_g, "gating mass"),
    ):
        require_positive(value, label)
    if pour_time_s < 0:
        raise ValidationError(f"pour time must not be negative, got {pour_time_s}")
    with store.audited(actor, "create", "gating_design", cleaned) as entry:
        entry.detail = f"part={part} rev={revision.strip().upper()} system={chosen}"
        store.insert_unique(
            "INSERT INTO gating_designs (code, part_number, revision, system, "
            "sprue_area_mm2, runner_area_mm2, ingate_area_mm2, casting_g, gating_g, "
            "pour_time_s, notes, actor, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                cleaned,
                part,
                revision.strip().upper() or "A",
                chosen,
                sprue_area_mm2,
                runner_area_mm2,
                ingate_area_mm2,
                casting_g,
                gating_g,
                pour_time_s,
                notes.strip(),
                entry.actor,
                utc_now(),
            ),
            "gating design",
            cleaned,
        )
    return get_design(store, cleaned)


def _decorate(store: Store, rows: Rows) -> Rows:
    store.attach_children(rows, "gating_trials", "design_id", "trials", "poured_on, code")
    for row in rows:
        poured = int(row["casting_g"]) + int(row["gating_g"])
        row["yield_bp"] = int(row["casting_g"]) * 10_000 // poured
        sprue = int(row["sprue_area_mm2"])
        row["runner_ratio_milli"] = int(row["runner_area_mm2"]) * 1000 // sprue
        row["ingate_ratio_milli"] = int(row["ingate_area_mm2"]) * 1000 // sprue
        row["trial_count"] = len(row["trials"])
        row["passed_trials"] = sum(1 for t in row["trials"] if t["verdict"] == "pass")
    return rows


def get_design(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT * FROM gating_designs WHERE code = ?", code, "gating design", "design code"
    )
    return _decorate(store, [row])[0]


def list_designs(store: Store, part_number: str | None = None, status: str | None = None) -> Rows:
    rows = store.filtered(
        "SELECT * FROM gating_designs",
        [
            ("part_number = ?", part_number.strip() if part_number else None),
            specs.member_filter("status = ?", status, specs.GATING_DESIGN_STATUSES, "status"),
        ],
        "part_number, revision",
    )
    return _decorate(store, rows)


def approved_design(store: Store, part_number: str) -> dict[str, Any] | None:
    """The approved gating design in force for a part, if any."""
    row = store.one(
        "SELECT * FROM gating_designs WHERE part_number = ? AND status = 'approved'",
        (part_number.strip(),),
    )
    return _decorate(store, [row])[0] if row else None


def record_trial(
    store: Store,
    actor: str | None,
    code: str,
    design_code: str,
    molds_poured: int,
    molds_good: int,
    poured_on: str | None = None,
    heat_code: str | None = None,
    misruns: int = 0,
) -> dict[str, Any]:
    """Pour a trial of a draft design; the verdict derives from good
    molds against poured molds with no misruns allowed to pass."""
    cleaned = clean_code(code, "trial code")
    require_positive(molds_poured, "molds poured")
    if not 0 <= molds_good <= molds_poured:
        raise ValidationError(f"good molds {molds_good} outside 0..{molds_poured} poured")
    if misruns < 0 or misruns > molds_poured - molds_good:
        raise ValidationError(f"misruns {misruns} exceed the defective molds")
    day = date_or_today(poured_on, "poured on")
    verdict = "pass" if molds_good == molds_poured and misruns == 0 else "fail"
    with store.audited(actor, "record_trial", "gating_design", design_code) as entry:
        design = get_design(store, design_code)
        entry.code = design["code"]
        if design["status"] == "retired":
            raise ConflictError(f"design {design['code']} is retired; trials are closed")
        entry.detail = f"good={molds_good}/{molds_poured} verdict={verdict}"
        heat_id = store.resolve_code("heats", heat_code, "heat") if heat_code else None
        store.insert_unique(
            "INSERT INTO gating_trials (code, design_id, heat_id, poured_on, "
            "molds_poured, molds_good, misruns, verdict, actor, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                cleaned,
                design["id"],
                heat_id,
                day,
                molds_poured,
                molds_good,
                misruns,
                verdict,
                entry.actor,
                utc_now(),
            ),
            "gating trial",
            cleaned,
        )
    return get_design(store, design_code)


def approve_design(
    store: Store,
    actor: str | None,
    code: str,
    approved_by: str,
    approved_on: str | None = None,
) -> dict[str, Any]:
    """Approve a design that has passed a trial; any previously
    approved revision of the part retires in the same transaction."""
    approver = clean_text(approved_by, "approved by")
    day = date_or_today(approved_on, "approved on")
    with store.audited(actor, "approve", "gating_design", code) as entry:
        design = get_design(store, code)
        entry.code = design["code"]
        if design["status"] != "draft":
            raise ConflictError(
                f"design {design['code']} is {design['status']}; only a draft approves"
            )
        if not design["passed_trials"]:
            raise ConflictError(f"design {design['code']} has no passed trial pour on record")
        entry.detail = f"part={design['part_number']} yield_bp={design['yield_bp']}"
        store.conn.execute(
            "UPDATE gating_designs SET status = 'retired' "
            "WHERE part_number = ? AND status = 'approved'",
            (design["part_number"],),
        )
        store.conn.execute(
            "UPDATE gating_designs SET status = 'approved', approved_by = ?, "
            "approved_on = ? WHERE id = ?",
            (approver, day, design["id"]),
        )
    return get_design(store, code)


def gating_report(store: Store) -> dict[str, Any]:
    """Approved designs by yield, lowest first, with trial outcomes."""
    totals = store.aggregate(
        "SELECT COUNT(*) AS designs, SUM(status = 'approved') AS approved, "
        "SUM(status = 'draft') AS drafts FROM gating_designs"
    )
    trials = store.aggregate(
        "SELECT COUNT(*) AS trials, SUM(verdict = 'pass') AS passed, "
        "COALESCE(SUM(misruns), 0) AS misruns FROM gating_trials"
    )
    approved = [
        {
            "code": row["code"],
            "part_number": row["part_number"],
            "revision": row["revision"],
            "yield_bp": row["yield_bp"],
        }
        for row in list_designs(store, status="approved")
    ]
    approved.sort(key=lambda item: int(item["yield_bp"]))
    return {
        "designs": int(totals["designs"]),
        "approved": int(totals["approved"] or 0),
        "drafts": int(totals["drafts"] or 0),
        "trials": int(trials["trials"]),
        "passed_trials": int(trials["passed"] or 0),
        "misruns": int(trials["misruns"]),
        "approved_by_yield": approved,
    }
