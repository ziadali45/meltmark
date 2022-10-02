# Runbook

Day-to-day operation and the failure modes worth knowing. Meltmark is a
single CLI over one SQLite file; there is no service to restart.

## Routine checks

| When | Check | Why |
| --- | --- | --- |
| Daily | `meltmark health` | Integrity, foreign keys, schema, file mode |
| Daily | `meltmark schedule list --since <today>` | Today's heats, cycles, pours, maintenance |
| Daily | `meltmark schedule risk` | Orders whose route no longer fits the due date |
| Weekly | `meltmark --actor sam quote expire-overdue` | Sent quotations past validity |
| Weekly | `meltmark shipment backorders` | Confirmed orders still owed castings |
| Weekly | `meltmark invoice ageing` | Open balances by days overdue |
| Weekly | `meltmark report wip` | Lots waiting at each route step |
| Monthly | `meltmark report scrap-cost --rate-card <card>` | Scrap cost by reason, alloy, period |
| Monthly | `meltmark report first-pass-yield` | Yield trend |
| Monthly | `meltmark backup backups/foundry-YYYY-MM.db` | Offline copy, mode `0600` |

## Backup and restore

`backup <path>` copies the database to a new file; it refuses to
overwrite. `restore <path>` puts a backup onto the `--db` path and
refuses if that path exists — move the damaged file aside first, never
delete it until the restore is verified with `health` and a spot check
(`report summary`). Keep backups off the machine that holds the live
database; the export bundle (`export --out`) is a second, portable copy
that imports into any Meltmark database.

## Failure modes

**Exit 2, validation.** The input itself is unusable: fractional cents,
a date that is not `YYYY-MM-DD`, a timestamp without a timezone offset,
an unknown vocabulary value. Nothing was written. Fix the input; the
error names the field and the expected shape.

**Exit 1, conflict.** The input is well-formed but the recorded state
refuses it: shipping unaccepted castings, invoicing past the shipped
quantity, booking over a maintenance window, receiving past a purchase
order line. Nothing was written. The error names the blocking record;
resolve the state (inspect, reschedule, receive less) rather than
forcing the write — there is no force flag, by design.

**Exit 1, partial import.** Some bundle rows landed and some were
rejected, each reported by section, index and reason. Re-running the
same bundle reports the landed rows as duplicates; fix the rejected
rows in the bundle and import only those sections, or restore the
pre-import backup and import the corrected bundle whole. Take a backup
before any import you cannot regenerate.

**Health degraded, exit 0.** Loose database file permissions. Tighten
to `0600`; the data is fine.

**Health exit 1.** Integrity, foreign-key or schema problem. Stop
writing. Restore the newest backup that passes `health`, then replay
work from the audit trail of the damaged file if it still opens
read-only (`audit list`). Do not edit the database by hand: recorded
balances, allocations and route history assume the domain rules held.

**Locked database.** Another Meltmark process holds the write
transaction. Transactions are short; wait and retry. A lock that
persists means a process died mid-write — SQLite recovers the journal
on next open, and `health` confirms the result.

## Audit questions

`audit list --entity <kind> --code <code>` answers who changed a record
and when; `--actor-filter` narrows by person. The audit trail is
append-only: imports append their rows and their own import entries,
and no command rewrites it.
