"""Shell room: ceramic shells built coat by coat on wax
patterns for investment casting.

Readiness is counted, not eyeballed: a build carries a target
layer count for its part, each coat is recorded with slurry,
stucco and drying minutes, and the build can move to ready
only when recorded layers reach the target. Scrapped shells
stay on the register with their layer history, so shell yield
is measured instead of remembered."""

from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Rows, Store
from meltmark.units import clean_code, clean_text, date_or_today, require_positive


def create_build(
    store: Store,
    actor: str | None,
    code: str,
    part_number: str,
    target_layers: int,
    pattern_code: str = "",
    started_on: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Start one shell build with its target layer count."""
    cleaned = clean_code(code, "shell build code")
    require_positive(target_layers, "target layers")
    store.insert_audited(
        actor,
        "shell_build",
        cleaned,
        f"part={part_number.strip()} target_layers={target_layers}",
        "shell_builds",
        {
            "code": cleaned,
            "part_number": clean_text(part_number, "part number"),
            "pattern_code": pattern_code.strip(),
            "target_layers": target_layers,
            "status": "building",
            "started_on": date_or_today(started_on, "started on"),
            "notes": notes.strip(),
        },
        "shell build",
    )
    return get_build(store, cleaned)


def _decorate(store: Store, rows: Rows) -> Rows:
    store.attach_children(rows, "shell_layers", "build_id", "layers", "layer_no, code")
    for row in rows:
        layers = row["layers"]
        row["layer_count"] = len(layers)
        row["layers_remaining"] = max(0, int(row["target_layers"]) - len(layers))
        row["total_dried_minutes"] = sum(int(layer["dried_minutes"]) for layer in layers)
        row["prime_layers"] = sum(1 for layer in layers if layer["kind"] == "prime")
    return rows


def get_build(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT * FROM shell_builds WHERE code = ?", code, "shell build", "shell build code"
    )
    return _decorate(store, [row])[0]


def list_builds(
    store: Store,
    part_number: str | None = None,
    status: str | None = None,
) -> Rows:
    rows = store.filtered(
        "SELECT * FROM shell_builds",
        [
            ("part_number = ?", part_number.strip() if part_number else None),
            specs.member_filter("status = ?", status, specs.SHELL_BUILD_STATUSES, "status"),
        ],
        "started_on, code",
    )
    return _decorate(store, rows)


def set_build_status(
    store: Store,
    actor: str | None,
    code: str,
    status: str,
) -> dict[str, Any]:
    """Move a build; ready requires the target layer count and
    scrapped is terminal."""
    build = get_build(store, code)
    chosen = specs.check_member(status, specs.SHELL_BUILD_STATUSES, "status")
    if build["status"] == "scrapped" and chosen != "scrapped":
        raise ConflictError(f"shell build {build['code']} is scrapped; status is final")
    if chosen == "ready" and int(build["layers_remaining"]) > 0:
        raise ConflictError(
            f"shell build {build['code']} has {build['layer_count']} of "
            f"{build['target_layers']} layers; not ready"
        )
    if chosen == build["status"]:
        return build
    with store.audited(actor, "shell_build_status", "shell_build", str(build["code"])) as entry:
        entry.code = build["code"]
        entry.detail = f"{build['status']}->{chosen}"
        store.conn.execute("UPDATE shell_builds SET status = ? WHERE id = ?", (chosen, build["id"]))
    return get_build(store, str(build["code"]))


def add_layer(
    store: Store,
    actor: str | None,
    code: str,
    build_code: str,
    kind: str,
    slurry: str = "",
    stucco: str = "",
    dried_minutes: int = 0,
    applied_on: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Apply one coat; layer number is the next in sequence and
    the first coat must be the prime coat."""
    cleaned = clean_code(code, "layer code")
    build = get_build(store, build_code)
    if build["status"] in ("ready", "scrapped"):
        raise ConflictError(f"shell build {build['code']} is {build['status']}; layers closed")
    chosen = specs.check_member(kind, specs.SHELL_LAYER_KINDS, "layer kind")
    if dried_minutes < 0:
        raise ValidationError("dried minutes must not be negative")
    layer_no = int(build["layer_count"]) + 1
    if layer_no == 1 and chosen != "prime":
        raise ConflictError("first shell layer must be the prime coat")
    if layer_no > 1 and chosen == "prime":
        raise ConflictError("prime coat is only the first shell layer")
    store.insert_audited(
        actor,
        "shell_layer",
        cleaned,
        f"build={build['code']} layer_no={layer_no} kind={chosen}",
        "shell_layers",
        {
            "code": cleaned,
            "build_id": build["id"],
            "layer_no": layer_no,
            "kind": chosen,
            "slurry": slurry.strip(),
            "stucco": stucco.strip(),
            "dried_minutes": dried_minutes,
            "applied_on": date_or_today(applied_on, "applied on"),
            "notes": notes.strip(),
        },
        "shell layer",
    )
    return get_build(store, str(build["code"]))


def shell_report(store: Store) -> dict[str, Any]:
    """Shell yield: ready, in progress and scrapped builds, with
    builds still short of their layer target named."""
    builds = list_builds(store)
    ready = [b for b in builds if b["status"] == "ready"]
    scrapped = [b for b in builds if b["status"] == "scrapped"]
    short = [
        {
            "code": b["code"],
            "part_number": b["part_number"],
            "layers": b["layer_count"],
            "target_layers": b["target_layers"],
        }
        for b in builds
        if b["status"] in ("building", "drying") and int(b["layers_remaining"]) > 0
    ]
    finished = len(ready) + len(scrapped)
    return {
        "builds": len(builds),
        "ready": len(ready),
        "scrapped": len(scrapped),
        "yield_bp": len(ready) * 10000 // finished if finished else None,
        "short_of_target": short,
    }
