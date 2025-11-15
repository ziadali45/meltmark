"""Visitor and contractor passes: who is on site, under whose
host, and whether their induction and pass are still valid.

Signing in needs an unexpired pass; contractors also need a
recorded induction. Anyone on site past expiry is an overstay
on the report, so the gate list never silently ages."""

from datetime import date
from typing import Any

from meltmark import specs, transitions
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Rows, Store
from meltmark.units import as_of_date, clean_code, clean_text, date_or_today


def issue_pass(
    store: Store,
    actor: str | None,
    code: str,
    kind: str,
    person_name: str,
    expires_on: str,
    company: str = "",
    host_code: str = "",
    induction_on: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Issue one site pass with an expiry date."""
    cleaned = clean_code(code, "pass code")
    if kind not in specs.PASS_KINDS:
        raise ValidationError(f"kind must be one of {', '.join(specs.PASS_KINDS)}")
    store.insert_audited(
        actor,
        "site_pass",
        cleaned,
        f"kind={kind} person={person_name.strip()}",
        "site_passes",
        {
            "code": cleaned,
            "kind": kind,
            "person_name": clean_text(person_name, "person name"),
            "company": company.strip(),
            "host_code": host_code.strip(),
            "induction_on": date_or_today(induction_on, "induction date") if induction_on else None,
            "expires_on": date_or_today(expires_on, "expiry date"),
            "status": "issued",
            "notes": notes.strip(),
        },
        "site pass",
    )
    return get_pass(store, cleaned)


def _decorate(store: Store, rows: Rows, as_of: date) -> Rows:
    store.attach_children(rows, "pass_events", "pass_id", "events", "event_on, code")
    for row in rows:
        row["visits"] = sum(1 for e in row["events"] if e["event_kind"] == "sign_in")
        row["expired"] = str(row["expires_on"]) < as_of.isoformat()
        row["overstay"] = row["status"] == "on_site" and row["expired"]
        row["inducted"] = row["induction_on"] is not None
    return rows


def get_pass(store: Store, code: str, as_of: str | None = None) -> dict[str, Any]:
    row = store.by_code("SELECT * FROM site_passes WHERE code = ?", code, "pass", "pass code")
    return _decorate(store, [row], as_of_date(as_of))[0]


def list_passes(store: Store, status: str | None = None, as_of: str | None = None) -> Rows:
    rows = store.filtered(
        "SELECT * FROM site_passes",
        [specs.member_filter("status = ?", status, specs.PASS_STATUSES, "status")],
        "expires_on, code",
    )
    return _decorate(store, rows, as_of_date(as_of))


# Issued, on site, left, revoked; revoked is terminal.
set_pass_status = transitions.status_setter(
    "site_pass", "site_passes", "pass", get_pass,
    specs.PASS_STATUSES, final=("revoked",),
    final_suffix="; status is final", action="site_pass_status",
    allow_noop=True, detail_arrow=True,
)  # fmt: skip


def _event(
    store: Store,
    actor: str | None,
    code: str,
    site_pass: dict[str, Any],
    event_kind: str,
    event_on: str | None,
) -> None:
    store.insert_audited(
        actor,
        "pass_event",
        clean_code(code, "event code"),
        f"pass={site_pass['code']} kind={event_kind}",
        "pass_events",
        {
            "code": clean_code(code, "event code"),
            "pass_id": site_pass["id"],
            "event_kind": event_kind,
            "event_on": date_or_today(event_on, "event date"),
            "notes": "",
        },
        "pass event",
    )


def sign_in(
    store: Store,
    actor: str | None,
    code: str,
    pass_code: str,
    event_on: str | None = None,
) -> dict[str, Any]:
    """Sign a pass holder in; expired or uninducted refused."""
    site_pass = get_pass(store, pass_code, as_of=event_on)
    if site_pass["status"] not in ("issued", "left"):
        raise ConflictError(f"pass {site_pass['code']} is {site_pass['status']}")
    if site_pass["expired"]:
        raise ConflictError(f"pass {site_pass['code']} expired {site_pass['expires_on']}")
    if site_pass["kind"] == "contractor" and not site_pass["inducted"]:
        raise ConflictError(f"contractor pass {site_pass['code']} has no induction")
    _event(store, actor, code, site_pass, "sign_in", event_on)
    set_pass_status(store, actor, str(site_pass["code"]), "on_site")
    return get_pass(store, str(site_pass["code"]), as_of=event_on)


def sign_out(
    store: Store,
    actor: str | None,
    code: str,
    pass_code: str,
    event_on: str | None = None,
) -> dict[str, Any]:
    """Sign a pass holder out at the gate."""
    site_pass = get_pass(store, pass_code, as_of=event_on)
    if site_pass["status"] != "on_site":
        raise ConflictError(f"pass {site_pass['code']} is not on site")
    _event(store, actor, code, site_pass, "sign_out", event_on)
    set_pass_status(store, actor, str(site_pass["code"]), "left")
    return get_pass(store, str(site_pass["code"]), as_of=event_on)


def report(store: Store, as_of: str | None = None) -> dict[str, Any]:
    """Who is on site, overstays and passes expiring soon."""
    passes = list_passes(store, as_of=as_of)
    on_site = [p for p in passes if p["status"] == "on_site"]
    return {
        "passes": len(passes),
        "on_site": len(on_site),
        "overstays": [
            {"code": p["code"], "person_name": p["person_name"], "expires_on": p["expires_on"]}
            for p in on_site
            if p["overstay"]
        ],
        "expired": [p["code"] for p in passes if p["expired"] and p["status"] != "revoked"],
        "uninducted_contractors": [
            p["code"] for p in passes if p["kind"] == "contractor" and not p["inducted"]
        ],
        "by_kind": {
            kind: sum(1 for p in on_site if p["kind"] == kind) for kind in specs.PASS_KINDS
        },
    }
