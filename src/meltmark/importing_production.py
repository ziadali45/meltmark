"""Bundle import for production entities.

Recorded state is restored as recorded (status, timestamps, lining wear),
with vocabulary and references validated loudly per row. Re-running domain
transitions would reject valid history — a poured mold's order may since
have completed — so restoration inserts the row and audits the import."""

from collections.abc import Callable
from typing import Any

from meltmark import specs
from meltmark.bundle_rows import insert_recorded, integer, opt_int, opt_text, resolve, row, text
from meltmark.store import Store, utc_now

Handler = Callable[[Store, str, Any, int], None]


def _ladle(store: Store, actor: str, raw: Any, index: int) -> None:
    data = row(
        raw,
        "ladles",
        index,
        {
            "code",
            "name",
            "capacity_g",
            "status",
            "lining_heats",
            "lining_limit",
            "preheat_temp_c",
            "last_preheat_at",
            "created_at",
        },
    )
    code = text(data, "code")
    insert_recorded(
        store,
        "ladle",
        {
            "code": code,
            "name": text(data, "name"),
            "capacity_g": integer(data, "capacity_g"),
            "status": specs.check_member(
                opt_text(data, "status") or "available", specs.LADLE_STATUSES, "status"
            ),
            "lining_heats": integer(data, "lining_heats") if "lining_heats" in data else 0,
            "lining_limit": opt_int(data, "lining_limit"),
            "preheat_temp_c": opt_int(data, "preheat_temp_c"),
            "last_preheat_at": opt_text(data, "last_preheat_at"),
            "created_at": opt_text(data, "created_at") or utc_now(),
        },
        code,
    )
    store.audit(actor, "import", "ladle", code)


def _mold(store: Store, actor: str, raw: Any, index: int) -> None:
    data = row(
        raw,
        "molds",
        index,
        {
            "code",
            "order_code",
            "pattern_code",
            "alloy_code",
            "cavities",
            "casting_g",
            "gating_g",
            "riser_g",
            "status",
            "heat_code",
            "poured_g",
            "created_at",
            "poured_at",
            "shakeout_at",
        },
    )
    code = text(data, "code")
    insert_recorded(
        store,
        "mold",
        {
            "code": code,
            "order_id": resolve(store, "order", text(data, "order_code")),
            "pattern_id": resolve(store, "tooling", opt_text(data, "pattern_code")),
            "alloy_id": resolve(store, "alloy", text(data, "alloy_code")),
            "cavities": integer(data, "cavities"),
            "casting_g": integer(data, "casting_g"),
            "gating_g": integer(data, "gating_g") if "gating_g" in data else 0,
            "riser_g": integer(data, "riser_g") if "riser_g" in data else 0,
            "status": specs.check_member(
                opt_text(data, "status") or "prepared", specs.MOLD_STATUSES, "status"
            ),
            "heat_id": resolve(store, "heat", opt_text(data, "heat_code")),
            "poured_g": opt_int(data, "poured_g"),
            "created_at": opt_text(data, "created_at") or utc_now(),
            "poured_at": opt_text(data, "poured_at"),
            "shakeout_at": opt_text(data, "shakeout_at"),
        },
        code,
    )
    store.audit(actor, "import", "mold", code)


def _core(store: Store, actor: str, raw: Any, index: int) -> None:
    data = row(
        raw,
        "cores",
        index,
        {
            "code",
            "mold_code",
            "core_box_code",
            "quantity",
            "sand_g",
            "binder_g",
            "binder_kind",
            "status",
            "created_at",
        },
    )
    code = text(data, "code")
    insert_recorded(
        store,
        "core",
        {
            "code": code,
            "mold_id": resolve(store, "mold", text(data, "mold_code")),
            "core_box_id": resolve(store, "tooling", opt_text(data, "core_box_code")),
            "quantity": integer(data, "quantity"),
            "sand_g": integer(data, "sand_g"),
            "binder_g": integer(data, "binder_g"),
            "binder_kind": specs.check_member(
                text(data, "binder_kind"), specs.BINDER_KINDS, "binder kind"
            ),
            "status": specs.check_member(
                opt_text(data, "status") or "made", specs.CORE_STATUSES, "status"
            ),
            "created_at": opt_text(data, "created_at") or utc_now(),
        },
        code,
    )
    store.audit(actor, "import", "core", code)


PRODUCTION_SECTIONS: tuple[tuple[str, Handler], ...] = (
    ("ladles", _ladle),
    ("molds", _mold),
    ("cores", _core),
)
