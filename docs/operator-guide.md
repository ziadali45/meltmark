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
business code (bundle version 3; version 1 and 2 bundles still import).
`import bundle.json` restores row by row with a savepoint per row: good
rows land, bad rows are reported by section and index, and a partial
import exits 1. Imported audit rows append; the existing trail is never
wiped. `backup` and `restore` copy the database file itself; restore
refuses to overwrite an existing path.
