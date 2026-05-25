"""Shared production-line run recording: coating and shakeout
lines both judge each run against recorded windows, refuse
runs on retired lines, and price material per unit. The
judgement itself stays with each line type; the recording,
refusal and summarising live here once, parameterised by a
LineKind describing the line's tables and audit names."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from meltmark import transitions
from meltmark.errors import ConflictError
from meltmark.store import Rows, Store
from meltmark.units import clean_code, clean_text, date_or_today, require_positive, total_int

Getter = Callable[[Store, str], dict[str, Any]]

REQUIRED = object()
Spec = tuple[tuple[str, Any], ...]


def _bind(spec: Spec, values: tuple[Any, ...], kwargs: dict[str, Any], what: str) -> dict[str, Any]:
    """Bind positional and keyword arguments to a declared
    parameter spec, refusing unknown, duplicated or missing
    names the way a plain function signature would."""
    names = [name for name, _ in spec]
    if len(values) > len(names):
        raise TypeError(f"{what} takes at most {len(names)} measured arguments")
    bound: dict[str, Any] = {}
    for name, value in zip(names, values, strict=False):
        bound[name] = value
    for name, value in kwargs.items():
        if name not in names:
            raise TypeError(f"{what} got an unexpected argument {name!r}")
        if name in bound:
            raise TypeError(f"{what} got multiple values for {name!r}")
        bound[name] = value
    for name, default in spec:
        if name not in bound:
            if default is REQUIRED:
                raise TypeError(f"{what} missing required argument {name!r}")
            bound[name] = default
    return bound


def summarise_runs(row: dict[str, Any], quantity_as: str) -> int:
    """Run count, total quantity and action-required count
    for a line row carrying its runs; returns the quantity."""
    runs = row["runs"]
    quantity = sum(int(run["quantity"]) for run in runs)
    row["run_count"] = len(runs)
    row[quantity_as] = quantity
    row["action_runs"] = sum(1 for run in runs if run["verdict"] == "action_required")
    return quantity


def per_unit_milli(total: int, quantity: int) -> int | None:
    """A total spread over produced units, in milli-units;
    None before anything has been produced."""
    return total * 1000 // quantity if quantity else None


def line_decorator(
    run_table: str,
    child_table: str,
    child_key: str,
    child_order: str,
    quantity_as: str,
    sum_fields: dict[str, str],
    per_unit_as: str,
    per_unit_field: str,
) -> Callable[[Store, Rows], Rows]:
    """Decorator for one line type: attach runs and the child
    material/return rows, summarise both, and price the child
    total per produced unit."""

    def decorate(store: Store, rows: Rows) -> Rows:
        store.attach_children(rows, run_table, "line_id", "runs", "run_on, code")
        store.attach_children(rows, child_table, "line_id", child_key, child_order)
        for row in rows:
            quantity = summarise_runs(row, quantity_as)
            for derived, field in sum_fields.items():
                row[derived] = total_int(row[child_key], field)
            row[per_unit_as] = per_unit_milli(int(row[per_unit_field]), quantity)
        return rows

    return decorate


def line_report(
    rows: Rows,
    quantity_as: str,
    total_fields: tuple[str, ...],
    per_line_fields: tuple[str, ...],
) -> dict[str, Any]:
    """Fleet report for one line type: line count, produced
    quantity, action runs, named child totals, and the same
    figures per line."""
    report: dict[str, Any] = {
        "lines": len(rows),
        quantity_as: total_int(rows, quantity_as),
        "action_runs": total_int(rows, "action_runs"),
    }
    for field in total_fields:
        report[field] = total_int(rows, field)
    report["per_line"] = [{field: row[field] for field in per_line_fields} for row in rows]
    return report


@dataclass(frozen=True)
class LineKind:
    """Identity of one production-line type: audit entity
    names, run table and the getter that decorates a line."""

    line_entity: str
    line_what: str
    run_entity: str
    run_table: str
    run_what: str
    get_line: Getter

    def create_line(
        self,
        store: Store,
        actor: str | None,
        code: str,
        name: str,
        detail: str,
        fields: dict[str, Any],
        notes: str,
    ) -> dict[str, Any]:
        """Register one line in standby under audit, with its
        type-specific recorded windows as fields."""
        cleaned = clean_code(code, f"{self.line_what} code")
        store.insert_audited(
            actor,
            self.line_entity,
            cleaned,
            detail,
            f"{self.line_entity}s",
            {
                "code": cleaned,
                "name": clean_text(name, "line name"),
                "status": "standby",
                **fields,
                "notes": notes.strip(),
            },
            self.line_what,
        )
        return self.get_line(store, cleaned)

    def registrar(
        self,
        spec: Spec,
        prepare: Callable[[dict[str, Any]], tuple[str, dict[str, Any]]],
    ) -> Callable[..., dict[str, Any]]:
        """The register_line function for this line type: bind
        its recorded-window arguments, let the type validate
        them into a detail and fields, then create the line."""

        def register_line(
            store: Store,
            actor: str | None,
            code: str,
            name: str,
            *values: Any,
            notes: str = "",
            **kwargs: Any,
        ) -> dict[str, Any]:
            detail, fields = prepare(_bind(spec, values, kwargs, "register_line"))
            return self.create_line(store, actor, code, name, detail, fields, notes)

        register_line.__doc__ = f"Register one {self.line_what} with its recorded windows."
        return register_line

    def run_recorder(
        self,
        spec: Spec,
        validate: Callable[[dict[str, Any]], None],
        judge: Callable[[dict[str, Any], dict[str, Any]], tuple[str, list[str]]],
    ) -> Callable[..., dict[str, Any]]:
        """The record_run function for this line type: bind its
        measured arguments, validate them, then judge and
        record the run against the line's windows."""

        def record_run(
            store: Store,
            actor: str | None,
            code: str,
            line_code: str,
            part_number: str,
            quantity: int,
            *values: Any,
            run_on: str | None = None,
            **kwargs: Any,
        ) -> dict[str, Any]:
            measured = _bind(spec, values, kwargs, "record_run")
            validate(measured)
            return self.judged_run(
                store,
                actor,
                code,
                line_code,
                part_number,
                quantity,
                run_on,
                lambda row: judge(row, measured),
                measured,
            )

        record_run.__doc__ = f"Record one {self.run_what}, judged against the line's windows."
        return record_run

    def status_setter(self, statuses: tuple[str, ...]) -> Callable[..., dict[str, Any]]:
        """Running, standby, maintenance, retired; retired is
        terminal for every production line type."""
        setter: Callable[..., dict[str, Any]] = transitions.status_setter(
            self.line_entity,
            f"{self.line_entity}s",
            self.line_what,
            self.get_line,
            statuses,
            final=("retired",),
            final_suffix="; status is final",
            action=f"{self.line_entity}_status",
            allow_noop=True,
            detail_arrow=True,
        )
        return setter

    def _open_line(self, store: Store, actor: str | None, entity: str, line_code: str) -> Any:
        entry = store.audited(actor, entity, self.line_entity, line_code)
        return entry

    def record_run(
        self,
        store: Store,
        actor: str | None,
        line_code: str,
        run_code: str,
        part_number: str,
        quantity: int,
        run_on: str,
        verdict: str,
        flags: list[str],
        measured: dict[str, Any],
    ) -> dict[str, Any]:
        """Insert one judged run under audit, refusing retired
        lines, and return the line with the recorded run named."""
        with self._open_line(store, actor, self.run_entity, line_code) as entry:
            row = self.get_line(store, line_code)
            entry.code = row["code"]
            if row["status"] == "retired":
                raise ConflictError(f"{self.line_what} {row['code']} is retired; runs closed")
            entry.detail = f"run={run_code} quantity={quantity} verdict={verdict}"
            store.insert_audited_row(
                entry,
                self.run_table,
                {
                    "code": run_code,
                    "line_id": row["id"],
                    "part_number": clean_text(part_number, "part number"),
                    "quantity": quantity,
                    "run_on": run_on,
                    **measured,
                    "verdict": verdict,
                },
                self.run_what,
                run_code,
            )
        result = self.get_line(store, line_code)
        result["recorded_run"] = {"code": run_code, "verdict": verdict, "flags": flags}
        return result

    def judged_run(
        self,
        store: Store,
        actor: str | None,
        code: str,
        line_code: str,
        part_number: str,
        quantity: int,
        run_on: str | None,
        judge: Callable[[dict[str, Any]], tuple[str, list[str]]],
        measured: dict[str, Any],
    ) -> dict[str, Any]:
        """Clean and judge one run against its line's recorded
        windows, then record it: the wrapper both line types
        share, with only the judgement and measured fields
        their own."""
        cleaned = clean_code(code, f"{self.run_what} code")
        require_positive(quantity, "quantity")
        verdict, flags = judge(self.get_line(store, line_code))
        return self.record_run(
            store,
            actor,
            line_code,
            cleaned,
            part_number,
            quantity,
            date_or_today(run_on, "run on"),
            verdict,
            flags,
            measured,
        )

    def record_child(
        self,
        store: Store,
        actor: str | None,
        *,
        child_entity: str,
        closed_what: str,
        line_code: str,
        child_code: str,
        detail: str,
        fields: dict[str, Any],
        table: str,
        what: str,
    ) -> dict[str, Any]:
        """Insert one material or return record against a line,
        refusing retired lines, and return the line."""
        with self._open_line(store, actor, child_entity, line_code) as entry:
            row = self.get_line(store, line_code)
            entry.code = row["code"]
            if row["status"] == "retired":
                raise ConflictError(
                    f"{self.line_what} {row['code']} is retired; {closed_what} closed"
                )
            entry.detail = detail
            store.insert_audited_row(
                entry,
                table,
                {"code": child_code, "line_id": row["id"], **fields},
                what,
                child_code,
            )
        return self.get_line(store, line_code)
