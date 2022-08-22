# Command reference

Global options come before the command:

```console
meltmark [--db PATH] [--actor NAME] [--json] [--log-level LEVEL] <command> ...
```

- `--db PATH` — SQLite database path (default `$MELTMARK_DB` or
  `meltmark.db`), created `0600`.
- `--actor NAME` — who is making the change (default `$MELTMARK_ACTOR`).
  Required for every mutation; recorded in the audit trail. This is
  attribution, not authentication.
- `--json` — emit JSON instead of text.
- `--log-level LEVEL` — structured JSON logs on stderr, one object per
  line (`DEBUG`/`INFO`/`WARNING`/`ERROR`/`CRITICAL`, default
  `$MELTMARK_LOG_LEVEL` or `WARNING`). Stdout carries only the payload.
  See `.env.example` for the environment variables; there are no secrets.

Exit codes everywhere: `0` answered, `1` negative or partial answer,
`2` unusable input or environment.

Units: money is USD (parsed exactly, fractional cents refused), mass is
kilograms on the command line and integer grams in storage, chemistry and
recipe percentages are percent (stored as basis points, 1 bp = 0.01%).

## Commands (117)

| Command | Purpose |
| --- | --- |
| `init` | Create the database if needed and report schema version |
| `health` | Integrity, foreign-key, schema-version and file-mode check; exit 1 if unhealthy |
| `alloy add --code --name --family [--melt-temp-c] [--pour-temp-c]` | Add an alloy |
| `alloy show CODE` | Show one alloy with its chemistry |
| `alloy list [--search] [--family]` | List alloys |
| `alloy set-status CODE active\|retired` | Activate or retire an alloy |
| `alloy chemistry-set CODE --element --min --max [--target]` | Set one element range (percent) |
| `alloy chemistry-check CODE ELEMENT=PCT...` | Judge a measured composition; exit 1 if it fails |
| `alloy hardness-set CODE --min-hb --max-hb` | Set the Brinell hardness spec judged on treatment certificates |
| `customer add --code --name [--contact]` | Add a customer |
| `customer list [--search]` | List customers with order counts |
| `tooling add --code --kind pattern\|core_box --name [--alloy] [--cavities] [--material]` | Add tooling |
| `tooling list [--kind] [--status]` | List tooling |
| `tooling set-status CODE available\|maintenance\|retired` | Set tooling status |
| `furnace add --code --name --kind --capacity-kg [--lining-limit]` | Add a furnace |
| `furnace list [--status]` | List furnaces with heat counts |
| `furnace set-status CODE available\|maintenance\|relining\|retired` | Set furnace status |
| `order add --code --customer --alloy --part --quantity --casting-weight-kg --unit-price [--tooling] [--revision] [--due-date]` | Add a casting order |
| `order show CODE` | Show one order with totals and allowed transitions |
| `order list [--status] [--search]` | List orders |
| `order transition CODE STATUS` | Move an order through its state machine |
| `heat add --code --furnace --alloy` | Plan a heat |
| `heat show CODE` | Show one heat with charge, cost, and yield |
| `heat list [--status] [--alloy]` | List heats |
| `heat charge-add CODE --kind --description --mass-kg [--cost-per-kg]` | Add charge material |
| `heat transition CODE melted\|cancelled` | Melt (consumes lining life) or cancel a heat |
| `heat outcome CODE --poured-kg --good-kg --returns-kg` | Record a pour and its mass balance |
| `heat plan-charge --total-kg KIND=PCT...` | Split a target mass by recipe percents |
| `mold add --code --order [--pattern] [--cavities] [--gating-kg] [--riser-kg]` | Prepare a mold for a confirmed order |
| `mold show CODE` | Show one mold with required metal and yield |
| `mold list [--status] [--order] [--heat]` | List molds |
| `mold allocate CODE --heat HEAT` | Promise a mold's required metal from a heat's charge |
| `mold deallocate CODE` | Release a prepared mold's heat allocation |
| `mold transition CODE STATUS [--poured-kg]` | Pour (with poured mass), shake out, close, or scrap |
| `core add --code --mold [--core-box] --quantity --sand-kg --binder-kg --binder-kind` | Make a core batch |
| `core show CODE` | Show one core batch with binder share |
| `core list [--mold] [--status]` | List core batches |
| `core set-status CODE installed\|scrapped` | Install or scrap a core batch |
| `core totals MOLD` | Sand and binder totals for a mold |
| `ladle add --code --name --capacity-kg [--lining-limit]` | Add a ladle |
| `ladle list [--status]` | List ladles with lining life |
| `ladle set-status CODE STATUS` | Set ladle status (relining resets lining) |
| `ladle preheat CODE --temp-c [--at]` | Record a ladle preheat |
| `pour start --code --heat --ladle [--temp-c] [--at]` | Open a pour from a melted heat |
| `pour show CODE` | Show one pour with its mold sequence and readings |
| `pour list [--status] [--heat]` | List pours |
| `pour mold CODE --mold MOLD [--poured-kg] [--temp-c] [--at]` | Pour the next mold in sequence |
| `pour reading CODE --temp-c [--mold] [--at]` | Record a temperature reading |
| `pour complete CODE [--leftover-kg] [--at]` | Finish a pour; leftover becomes returns |
| `pour cancel CODE` | Cancel a pour that poured no molds |
| `returns list [--alloy]` | Leftover returns stock by pour |
| `returns use --pour POUR --heat HEAT --mass-kg` | Charge returns into a planned heat |
| `lot shakeout --code --mold --good [--scrap] [--scrap-reason] [--at]` | Shake out a poured mold into a lot |
| `lot show CODE` | Show one lot with its finishing route |
| `lot list [--status] [--order] [--heat]` | List lots |
| `lot step-start CODE STEP [--at]` | Start the lot's current route step |
| `lot step-complete CODE STEP [--at] [--duration-minutes]` | Complete an in-progress step |
| `lot rework CODE --step STEP --reason REASON` | Send a lot back to a completed step |
| `lot scrap CODE --quantity N --reason REASON` | Scrap castings during finishing |
| `treatment-unit add --code --name --kind --capacity-kg` | Register a furnace, oven or quench tank |
| `treatment-unit list` | List treatment units with cycle counts |
| `treatment-unit set-status CODE STATUS` | Set a unit available, maintenance or retired |
| `treatment schedule --code --unit --lot --kind --start --end --peak-temp-c --soak-minutes --load-kg` | Book a cycle; overlapping cycles on one unit are refused |
| `treatment show CODE` | Show one cycle |
| `treatment list [--status] [--unit]` | List cycles |
| `treatment start CODE [--at]` | Start a planned cycle |
| `treatment complete CODE [--hardness-hb] [--at]` | Complete a running cycle, recording measured hardness |
| `treatment cancel CODE` | Cancel a planned cycle, freeing its window |
| `treatment certificate CODE` | Certificate data for a completed cycle, hardness judged vs alloy spec |
| `plan add --code --part --alloy [--revision] [--sample-size]` | Add an inspection plan for a part and alloy |
| `plan check-add CODE --name --kind [--min] [--max] [--nominal]` | Add a check; dimensional limits in mm, hardness in HB, NDT/visual pass/fail |
| `plan show CODE` | Show one plan with its checks |
| `plan list [--status] [--part]` | List inspection plans |
| `plan set-status CODE STATUS` | Activate or retire a plan; retired checks are frozen |
| `inspection open --code --lot --plan` | Open an inspection of a lot against a matching plan |
| `inspection record CODE --check [--measured-mm \| --measured-hb \| --verdict] [--note]` | Record one result; numeric checks are judged against plan limits |
| `inspection decide CODE accepted\|rejected [--reason]` | Accept only complete all-passing inspections; rejection needs a reason |
| `inspection show CODE` | Show one inspection with results and its order/heat/mold/lot chain |
| `inspection list [--status] [--lot]` | List inspections |
| `ncr raise --code --lot --reason --severity --description [--inspection]` | Raise a nonconformance against a lot |
| `ncr show CODE` | Show one nonconformance |
| `ncr list [--status] [--lot]` | List nonconformances |
| `ncr close CODE --disposition [--note]` | Close with scrap/rework/use-as-is/return-to-melt; use-as-is needs a note |
| `material add --code --kind --supplier --mass-kg [--cost-per-kg] [--grade] [--alloy] [--reorder-kg] [--received-at] [--chemistry ELEMENT=PCT...]` | Receive a charge-material lot with its certificate chemistry |
| `material show CODE` | Show one lot with chemistry, consumptions and valuation |
| `material list [--kind] [--alloy] [--low]` | List lots oldest first; `--low` only at/below reorder level |
| `material adjust CODE --delta-kg --reason` | Stocktake correction; negative is write-off, reason audited |
| `material charge --heat --mass-kg (--kind \| --lot)` | Charge a planned heat FIFO by kind or from a named lot; insufficient stock fails |
| `material report` | Stock by kind, exact valuation, and low-stock lots |
| `meter add --asset-kind furnace\|ladle\|treatment_unit --asset --reading-kwh [--at]` | Record a cumulative meter reading; backwards readings fail |
| `meter list [--asset-kind] [--asset]` | List meter readings |
| `energy record --source heat\|cycle --code --kwh [--price-per-kwh] [--at]` | Attribute exact kWh to a melted heat or running/completed cycle |
| `energy list [--source] [--asset]` | List energy entries with exact cost |
| `energy per-tonne [--since] [--until]` | Heat energy per tonne of charge by alloy over `[since, until)` |
| `energy allocation [--since] [--until]` | Energy cost allocated to orders; unallocated heat energy reported |
| `plan-maint add --code --asset-kind --asset --title [--interval-days] [--interval-heats] [--lining-threshold] [--at]` | Preventive plan; at least one trigger required |
| `plan-maint list [--as-of]` | Plans with due state and reasons |
| `plan-maint retire CODE` | Retire a plan |
| `plan-maint generate [--as-of]` | Raise work orders for due plans (idempotent) |
| `work add --code --asset-kind --asset --kind preventive\|breakdown\|reline\|inspection --title [--due-at] [--notes]` | Raise a work order; a breakdown downs the asset at once |
| `work show CODE` | Show one work order |
| `work list [--status] [--asset]` | List work orders |
| `work start CODE [--at]` | Start work; asset leaves service (reline where applicable) |
| `work complete CODE [--downtime-minutes] [--at] [--notes]` | Complete; reline resets lining, downtime recorded |
| `work cancel CODE` | Cancel a work order, releasing the asset if held |
| `work overdue [--as-of]` | Overdue open work and downtime by asset |
| `work relinings [--asset]` | Refractory relining records |
| `report summary` | Counts, open order value, yield by alloy, furnace use |
| `report yield-scrap [--since] [--until]` | Good vs scrap castings and mass by alloy, lots shaken out in `[since, until)` |
| `report wip` | Lots and good castings waiting at each finishing route step |
| `report utilisation` | Furnace, ladle and treatment-unit use with lining wear |
| `report trace --heat CODE \| --lot CODE \| --order CODE` | Full order -> heat -> pour -> mold -> lot -> treatment/inspection/NCR chain |
| `audit list [--entity] [--code] [--actor-filter] [--limit]` | Audit entries, newest first |
| `export [--out PATH]` | Export a JSON bundle |
| `import PATH` | Import a JSON bundle; partial import exits 1 |
| `backup PATH` | Back up the database to a new `0600` file |
| `restore PATH` | Restore a backup onto the `--db` path, which must not exist |

Order statuses: `draft -> confirmed -> in_production -> completed`, with
`cancelled` reachable from any non-terminal state. Confirming an order
requires an active alloy and available tooling.

Heat statuses: `planned -> melted -> poured`, with `cancelled` before
pouring. Charge mass may never exceed furnace capacity.

Mold statuses: `prepared -> poured -> shakeout -> closed`, with `scrapped`
reachable before closing. A mold's required metal is cavities times casting
weight plus gating and riser allowances; allocation promises that metal
against a heat's charge, and live allocations may never exceed the charge.
