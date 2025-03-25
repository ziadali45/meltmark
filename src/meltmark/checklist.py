"""Shared spine for checklist inspections: a parent inspection that
collects one condition finding per named component, then reports a
verdict once the required components are recorded.

Dust-collector and forklift inspections differ in their component
vocabularies, verdict rules, and extra readings, but the finding
mechanics are identical: findings only land on an open inspection,
each component is recorded once, and reporting closes the record.
Those mechanics live here so each domain module states only what
is specific to its equipment."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError
from meltmark.store import Rows, Store
from meltmark.units import clean_code


def components_in_condition(findings: list[dict[str, Any]], condition: str) -> list[str]:
    """Component names whose recorded condition equals ``condition``,
    in the order the findings were recorded."""
    return [f["component"] for f in findings if f["condition"] == condition]


def unchecked_components(components: tuple[str, ...], findings: list[dict[str, Any]]) -> list[str]:
    """Checklist components with no finding yet, in checklist order."""
    recorded = {f["component"] for f in findings}
    return [part for part in components if part not in recorded]


def record_component_finding(
    store: Store,
    actor: str | None,
    *,
    entity: str,
    findings_table: str,
    finding_label: str,
    code: str,
    inspection_code: str,
    load: Callable[[Store, str], dict[str, Any]],
    components: tuple[str, ...],
    conditions: tuple[str, ...],
    component: str,
    condition: str,
    note: str = "",
) -> None:
    """Record one component condition on an open inspection.

    ``load`` fetches the inspection with findings attached, inside
    the audited transaction, so the guards see the committed state.
    This owns the audited write: vocabulary checks, the
    open-inspection and once-per-component guards, and the finding
    row. ``entity``/``findings_table``/``finding_label`` are the
    caller's internal constants, never user input."""
    cleaned = clean_code(code, "finding code")
    part = specs.check_member(component, components, "component")
    state = specs.check_member(condition, conditions, "condition")
    with store.audited(actor, "record_finding", entity, inspection_code) as entry:
        inspection = load(store, inspection_code)
        entry.code = inspection["code"]
        if inspection["status"] != "open":
            raise ConflictError(f"inspection {inspection['code']} is reported; findings are closed")
        if any(f["component"] == part for f in inspection["findings"]):
            raise ConflictError(f"inspection {inspection['code']} already records {part}")
        entry.detail = f"component={part} condition={state}"
        store.insert_audited_row(
            entry,
            findings_table,
            {
                "code": cleaned,
                "inspection_id": inspection["id"],
                "component": part,
                "condition": state,
                "note": note.strip(),
            },
            finding_label,
            cleaned,
        )


def get_inspection(
    store: Store,
    *,
    table: str,
    label: str,
    code: str,
    decorate: Callable[[Store, Rows], Rows],
) -> dict[str, Any]:
    """Fetch one inspection by code and decorate it with findings.
    ``table``/``label`` are the caller's internal constants."""
    row = store.by_code(f"SELECT * FROM {table} WHERE code = ?", code, label, "inspection code")
    return decorate(store, [row])[0]


def list_inspections(
    store: Store,
    *,
    table: str,
    filters: list[tuple[str, Any]],
    decorate: Callable[[Store, Rows], Rows],
) -> Rows:
    """List inspections newest first under the caller's filters,
    each decorated with its findings."""
    rows = store.filtered(f"SELECT * FROM {table}", filters, "inspected_on DESC, code")
    return decorate(store, rows)


def require_open(inspection: dict[str, Any]) -> None:
    """Refuse to report an inspection that is already reported."""
    if inspection["status"] != "open":
        raise ConflictError(f"inspection {inspection['code']} is already reported")


def require_recorded(inspection: dict[str, Any], required: tuple[str, ...]) -> None:
    """Refuse to report until every required component has a finding,
    naming the missing ones so the operator can finish the walk."""
    missing = unchecked_components(required, inspection["findings"])
    if missing:
        raise ConflictError(f"findings missing for: {', '.join(missing)}")


@dataclass(frozen=True)
class Checklist:
    """One equipment checklist: its tables, vocabularies and
    decorator, stated once by the domain module. The methods own
    the shared get/list/record/report mechanics so the domain
    module keeps only its readings and verdict rule."""

    entity: str
    table: str
    findings_table: str
    label: str
    finding_label: str
    components: tuple[str, ...]
    conditions: tuple[str, ...]
    decorate: Callable[[Store, Rows], Rows]

    def get(self, store: Store, code: str) -> dict[str, Any]:
        return get_inspection(
            store, table=self.table, label=self.label, code=code, decorate=self.decorate
        )

    def list(self, store: Store, filters: list[tuple[str, Any]]) -> Rows:
        return list_inspections(store, table=self.table, filters=filters, decorate=self.decorate)

    def record(
        self,
        store: Store,
        actor: str | None,
        code: str,
        inspection_code: str,
        component: str,
        condition: str,
        note: str = "",
    ) -> dict[str, Any]:
        """Record one component condition on an open inspection."""
        record_component_finding(
            store,
            actor,
            entity=self.entity,
            findings_table=self.findings_table,
            finding_label=self.finding_label,
            code=code,
            inspection_code=inspection_code,
            load=self.get,
            components=self.components,
            conditions=self.conditions,
            component=component,
            condition=condition,
            note=note,
        )
        return self.get(store, inspection_code)

    def report(
        self,
        store: Store,
        actor: str | None,
        code: str,
        guard: Callable[[dict[str, Any]], None],
        verdict: Callable[[dict[str, Any]], tuple[str, str]],
    ) -> dict[str, Any]:
        """Report once the domain guard passes; ``verdict`` returns
        the verdict and audit detail for the decorated inspection."""
        with store.audited(actor, "report", self.entity, code) as entry:
            inspection = self.get(store, code)
            entry.code = inspection["code"]
            require_open(inspection)
            guard(inspection)
            outcome, detail = verdict(inspection)
            entry.detail = detail
            store.conn.execute(
                f"UPDATE {self.table} SET status = 'reported', verdict = ? WHERE id = ?",
                (outcome, inspection["id"]),
            )
        return self.get(store, code)
