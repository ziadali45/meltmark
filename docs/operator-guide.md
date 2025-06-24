# Operator guide

Meltmark is one CLI over one SQLite file. There is no server and no
login: `--actor` names who is making a change for the audit trail, and
every mutation refuses to run without it. Reads need no actor.

## Setup

```sh
meltmark --db foundry.db init
export MELTMARK_DB=foundry.db
export MELTMARK_ACTOR=sam
meltmark health
```

`init` creates the database if needed and reports its schema version;
migrations apply automatically on open. The database file is created
mode `0600`. `health` checks integrity, foreign keys, schema version
and file mode.

Output is rendered for people by default; `--json` emits JSON for
scripts. Logs are JSON lines on stderr (`--log-level`, default
`WARNING`), so stdout stays machine-readable. Exit codes: `0` answered,
`1` negative or partial answer (a conflict, a partial import), `2`
unusable input. Errors name the rule that refused, with the codes
involved.

## A day in the foundry

Reference data first: alloys with chemistry, customers, tooling,
furnaces, ladles, treatment units, suppliers, rate cards. Then the
commercial chain (see `commercial.md`): quotation, accept into orders,
purchase charge material, receive it into lots.

Production follows the metal:

1. Plan a heat on a furnace, add charge lines (drawing from material
   lots where the draw is specified), melt, record energy.
2. Prepare molds and cores against orders; allocate molds to the heat.
3. Pour through a ladle, recording mold temperatures and leftovers;
   returns go back to stock.
4. Shake out into lots — good plus scrap must account for every cavity,
   and scrap needs a reason code.
5. Work the finishing route step by step; rework sends a lot back with
   a reason and keeps the superseded attempts.
6. Heat-treat cycles on booked units; inspect against a plan; raise
   nonconformances for failures and disposition them.
7. Ship accepted castings, invoice the shipment, allocate payments.

Book the calendar as you plan (`scheduling-and-costs.md`): heats,
treatment cycles, pours and maintenance windows conflict-check each
other, and `schedule risk` flags orders whose remaining route no longer
fits before the due date.

## Sand, lab, crew and safety

Sand batches (`sand add`) declare the acceptable range for moisture,
clay, permeability and green strength; `sand test-add` judges a test
against those ranges and exits 1 when out of spec. `sand consume`
charges sand to a prepared mold and refuses when the batch's latest
test is out of spec, so an untested or failed batch cannot quietly
make molds; near-edge results warn but pass. Preparation, reclamation
and discard are stock events, and mold sand cost is exact.

The lab records spectrometer readings per heat in ppm
(`lab reading-add`), compared element by element with the alloy
specification. `lab correction-plan` calculates the ferroalloy grams
to reach target (or base metal to dilute) by exact mass balance,
capped at 5% of melt mass; `lab correction-record` stores the
addition made. A final reading must be released (`lab decide`) before
the heat pours: a held heat, or a final reading with no release after
it, blocks `pour start`. Releasing against a failing reading needs an
explicit override reason, which is recorded. `lab certificate` prints
the certificate of analysis for a heat or lot.

Employees carry roles, a labour rate and certified skills with
expiry; shifts may wrap midnight and rosters refuse overlaps.
`labour book` charges minutes to a heat, order, work order or route
step, with minutes past 480 in a day paid as overtime at
time-and-a-half. Naming an employee on pour start, treatment
completion or inspection decision requires the matching skill at
level 2 or above, unexpired — this is sign-off attribution recorded
in the audit trail, not authentication.

Safety: `safety incident-add` records incidents and near misses
(closing needs a corrective action), `safety permit-list` shows
permit state with expiry alerts, and an expired, suspended or
revoked permit linked to a furnace blocks melting on it.
`safety emissions-add` judges a reading against its limit and exits 1
over limit; equipment inspections are scheduled, completed once, and
listed overdue with exit 1. `safety report` summarises all of it.

Customer returns: `return authorise` against a dispatched shipment
(never more than shipped and unclaimed), `return receive` what
actually arrived, then disposition each lot to rework, scrap,
restock or credit — credit issues a linked credit note for the
received quantity at the order price. `return report` gives return
rates by customer and alloy.

## Habits that keep the data honest

- Record energy against the heat or cycle that burned it, at the price
  paid; cost reports read recorded history and never estimate.
- Scrap with a reason code at the step where it was found; scrap cost
  and first-pass yield are only as good as those events.
- Receive ferroalloys with their certificate reference and chemistry.
- Use business codes you recognise on paper travellers (`H-1042`,
  `LOT-88`); codes are unique per entity and appear in every report,
  bundle and audit row.
- Check `report wip`, `shipment backorders` and `invoice ageing` at
  the weekly review; check `schedule risk` before promising dates.

## Moving data

`export --out bundle.json` writes the whole database as JSON by
business code (bundle version 9; version 1 to 8 bundles still import,
with sections they do not carry importing as empty).
`import bundle.json` restores row by row with a savepoint per row: good
rows land, bad rows are reported by section and index, and a partial
import exits 1. Imported audit rows append; the existing trail is never
wiped. `backup` and `restore` copy the database file itself; restore
refuses to overwrite an existing path.
