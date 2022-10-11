# Scheduling and cost reports

## Production calendar

The calendar books planned work against the asset that runs it: a heat
on its furnace, a treatment cycle on its unit, a pour on a ladle, and
maintenance windows on any asset. One asset runs one booking at a time —
overlap is checked in SQL against planned entries, and for treatment
units also against the cycles themselves, so a maintenance window blocks
a cycle however it was booked. Back-to-back windows do not overlap.
Retired assets take no bookings; an asset in maintenance or relining
takes only maintenance windows.

```sh
meltmark --actor sam schedule book --code SCH-1 --kind heat --heat H-1 \
  --starts-at 2027-02-01T08:00:00+00:00 --ends-at 2027-02-01T12:00:00+00:00
meltmark --actor sam schedule book --code SCH-2 --kind maintenance \
  --asset-kind furnace --asset F1 \
  --starts-at 2027-02-02T08:00:00+00:00 --ends-at 2027-02-02T16:00:00+00:00 \
  --title "Inspect lining"
meltmark schedule list --asset F1 --since 2027-02-01T00:00:00+00:00
```

Rescheduling a planned entry keeps the old window and the reason in its
change history (`schedule show`), and the audit trail records who moved
it. Cancelling frees the window; marking done closes the booking. A
booking cannot return to planned — book a new one so the history stays
honest.

Treatment cycles booked directly with `treatment schedule` are refused
inside a planned maintenance window for that unit, with the window code
named in the error.

## Due-date risk

`schedule risk` projects whether open orders finish in time. Remaining
work is the longest chain of unfinished route steps among an order's
lots (lots run in parallel, steps do not); an order with nothing cast
yet projects a melt lead plus the whole finishing route. At
`--steps-per-day` pace (default 1, melt lead default 2 days) that gives
a projected finish date. Orders bucket as `overdue`, `at_risk`
(projected after the due date), `no_due_date`, or `on_track`, worst
first. Fully shipped orders drop out.

## Scrap and rework cost

Every scrap quantity is an event with a reason code and the step it was
found at, recorded at shakeout and whenever castings are scrapped from a
lot in route. `report scrap-cost --rate-card RC-1` prices those events
from the lot's own heat:

- material at the heat's charge cost per gram of required metal;
- energy at the heat's recorded energy cost per gram;
- labour for the route minutes the lot had absorbed, shared across its
  castings, priced from the named rate card.

Group by `--group-by reason|alloy|period`, and bound with `--since` /
`--until`. Amounts floor to whole cents from exact milli-cent products;
the raw casting count and scrap grams sit beside them.

`report rework-cost --rate-card RC-1` counts route steps beyond the
first attempt: attempts, minutes and labour cost by step and reason.
`report first-pass-yield` trends monthly lots that completed with no
rework and no scrap, in basis points, beside good and scrap castings.

These reports read recorded history only. A heat with no charge lines or
no energy entries contributes zero for that component rather than an
estimate, so a missing record shows up as an understated cost — record
charge and energy as the work happens.
