"""Physical assets behind one vocabulary: furnaces, ladles, treatment units.

Energy metering and maintenance both address an asset by (kind, code); this
module is the one place that resolves that pair to the owning table, its
status and its refractory lining, so neither feature re-implements the
mapping or lets a typo become a phantom asset."""

from typing import Any

from meltmark import furnaces, ladles, specs, treatment
from meltmark.store import Store
from meltmark.units import clean_code

_TABLES = {"furnace": "furnaces", "ladle": "ladles", "treatment_unit": "treatment_units"}


def get_asset(store: Store, kind: str, code: str) -> dict[str, Any]:
    """Resolve an asset or raise the owning module's not-found error. The
    returned row carries asset_kind/asset_code alongside its own fields."""
    kind = specs.check_member(kind, specs.ASSET_KINDS, "asset kind")
    code = clean_code(code, "asset code")
    if kind == "furnace":
        row = furnaces.get_furnace(store, code)
    elif kind == "ladle":
        row = ladles.get_ladle(store, code)
    else:
        row = treatment.get_unit(store, code)
        row.setdefault("lining_heats", None)
        row.setdefault("lining_limit", None)
        row.setdefault("lining_remaining", None)
    row["asset_kind"] = kind
    row["asset_code"] = row["code"]
    return row


def set_asset_status(store: Store, kind: str, asset_id: int, status: str) -> None:
    """Set an asset's status inside the caller's transaction. Table names
    come from the closed mapping above, never from input."""
    kind = specs.check_member(kind, specs.ASSET_KINDS, "asset kind")
    store.conn.execute(f"UPDATE {_TABLES[kind]} SET status = ? WHERE id = ?", (status, asset_id))


def reset_lining(store: Store, kind: str, asset_id: int) -> bool:
    """Zero the refractory counter after a reline. Treatment units have no
    lining counter, so relining one is reported as not applicable."""
    if kind == "treatment_unit":
        return False
    kind = specs.check_member(kind, specs.ASSET_KINDS, "asset kind")
    store.conn.execute(f"UPDATE {_TABLES[kind]} SET lining_heats = 0 WHERE id = ?", (asset_id,))
    return True
