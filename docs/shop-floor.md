# Shop floor: pattern, core, campaign, SPC, counts, cost

This guide covers the shop-floor areas: pattern shop and tooling
lifecycle, core shop, furnace campaigns and refractory, SPC and quality
analytics, cycle counts, and the full cost roll-up. Command syntax for
every command named here is in `docs/commands.md`.

## Pattern shop and tooling lifecycle

Every pattern and core box can carry a profile: storage location,
purchase cost, expected castings, acquisition date (`pattern
profile-set`, `pattern profile`, `pattern locations`). Inspections are
recorded with a result and optional next-due date (`pattern inspect`);
a failed inspection moves the tool to maintenance. Repairs block the
tool until finished or cancelled (`pattern repair-open`,
`pattern repair-finish`, `pattern repair-cancel`); a cancelled repair
keeps the tool in maintenance. Declared dimensions carry a nominal and
tolerance in millimetres, and each measurement is judged against the
band (`pattern dimension-define`, `pattern dimension-measure`,
`pattern dimensions`).

Usage counts manual castings plus cavities of molds actually poured
with the tool (`pattern usage-record`, `pattern usage`). Amortisation
spreads purchase plus completed repairs over expected or actual
castings, exact in milli-cents (`pattern amortisation`). Retirement
requires a reason and no open repair (`pattern retire`).

Forecasts state their basis: `pattern forecast` projects exhaustion
from the recorded usage rate only (mold cavities carry no date), and
says when no projection is possible. `pattern fleet-forecast` lists
tools by projected exhaustion and exits 1 when a replacement decision
falls inside the horizon. `pattern overdue-inspections` exits 1 when a
tool was never inspected or its promised date passed.
`pattern repair-burden` exits 1 when completed repairs exceed the
purchase price.

## Core shop

Core machines and sand/binder recipes are catalogued with status
(`core-shop machine-add`, `core-shop recipe-add`); binder share is
capped at 20 percent. Production batches record good and scrap cores,
machine, recipe, core box and sand mass (`core-shop produce`); scrap
is classified by reason and must reconcile with the batch
(`core-shop defect`, `core-shop defects`).

Core inventory by part is derived: good production minus issues to
molds plus count adjustments (`core-shop inventory`). Issuing cores
checks on-hand inside the transaction and requires a prepared mold
(`core-shop issue`). Assembly checks compare required and found cores
per mold and exit 1 on a mismatch (`core-shop check`,
`core-shop checks`).

`core-shop cover` projects days of stock per part at the recorded
issue rate and exits 1 on low cover. `core-shop yield-by` groups
good-core yield by machine or recipe, worst first; production without
the dimension recorded groups as unrecorded. `core-shop pass-rate`
reports assembly-check pass share overall and by part.

## Furnace campaigns and refractory

Refractory materials carry a kind and cost per kilogram
(`campaign refractory-add`). A campaign tracks one lining on one
furnace: heats in campaign are derived from the furnace lining
counter, never typed in (`campaign start`, `campaign show`,
`campaign list`). Consumption records mass and cost per use
(`campaign use`); lining thickness readings are stored in tenths of a
millimetre by location (`campaign lining`, `campaign lining-status`).
Coil and power-supply readings require at least one measured value
(`campaign power`).

End criteria judge heat limit, minimum lining thickness and maximum
age, each with measured value and limit; the command exits 1 when any
criterion trips (`campaign criteria`). Ending a campaign requires a
reason (`campaign end`). `campaign forecast` projects the date the
thinnest location reaches its minimum at its measured wear rate and
the date the heat limit arrives at the measured heat rate, and names
the binding (earlier) projection. Limits without a measurable rate
are listed, not guessed.

## SPC and quality analytics

Series track chemistry, hardness or dimensions in integer milli-units
(`spc series-add`, `spc point`, `spc points`). Statistics report mean,
sample sigma and Cp/Cpk/Cpu/Cpl as exact four-place decimals
(`spc stats`). The control chart applies out-of-control rules:
beyond 3 sigma, run of 8, trend of 6, two of three beyond 2 sigma
(`spc chart`, exit 1 when out of control). `spc capability` ranks
series by worst Cpk, filterable by alloy and part.

Points import from records already kept: final spectrometer readings
for chemistry (`spc import-chemistry`) and measured inspection
results for hardness or dimensional checks (`spc import-inspection`).
Imported values scale to milli-units and carry deterministic codes, so
re-importing skips what already landed. `spc drift` compares first-
and second-half means with a least-squares slope and recent-window
mean; `spc drift-report` ranks active series by absolute shift.

The data-quality audit runs cross-entity consistency checks that no
single domain rule owns and reports offending business codes; it never
repairs (`quality run`, exit 1 on error findings; `quality checks`
lists the catalogue). Shop reports summarise tooling utilisation,
core yield and defect pareto, and campaign health (`quality
shop-summary`, `quality tooling`, `quality core-yield`,
`quality core-defects`, `quality campaigns`).

## Cycle counts and inventory accuracy

A count session snapshots expected quantities at creation: material
lot remaining mass, one per non-retired tool, core on-hand by part
(`count create`). Recording a count marks variance lines; variance
needs an investigation and a second-actor approval before adjustment
or acceptance (`count record`, `count investigate`, `count adjust`,
`count accept`). The approver cannot be the counter. Material
adjustments move lot stock, core adjustments enter derived core
stock, and a missing tool goes to maintenance. Closing is blocked by
pending or unresolved variance (`count close`).

Recurring schedules create normal sessions and advance their due date
by the interval from the run date (`count schedule-create`,
`count schedule-due`, `count schedule-run`, `count schedule-status`).
Accuracy reporting covers exact-match rate by item kind
(`count accuracy`), per-session trend with change (`count trend`),
items varying in repeat sessions (`count offenders`, exit 1 when
any), and net variance direction by kind (`count shrinkage`).
Units differ by kind, so kinds are never summed together.

## Full cost roll-up

Standard costs declare per-casting components plus overhead basis
points, one active per part and alloy, alloy-specific preferred;
lab and overhead rates are a single active set (`cost standard-add`,
`cost rates-set`). Order cost is exact in milli-cents: heat-level
material, lab, heat energy and heat labour allocated by mold-mass
share, plus sand, direct labour, cycle energy, tooling amortisation
per good casting, overhead and scrap burden, against revenue and
margin (`cost order`, `cost lot`). Margin reports group by customer,
alloy and part, worst first; variance compares actual against
standard (`cost margin`, `cost variance`).

`cost what-if` scales named components by basis points and recomputes
overhead, total, margin and break-even. `cost sensitivity` ranks
components by total-cost impact at a chosen step. Both state their
basis and never write.

## Bundle transfer

Bundle version 8 covers all shop-floor sections above by business
code, with nested children (dimension readings, core defects, SPC
points, count lines). Import restores recorded state without
re-applying effects, and the audit trail stays append-only. Older
bundle versions 1 to 7 still import. See `docs/operator-guide.md`
for the transfer workflow.
