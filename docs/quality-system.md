# Quality system

The quality modules record the evidence a foundry quality system
runs on. Every record is attributed to an actor; attribution is not
authentication, and approvals that must be independent enforce it by
name (approver differs from owner or requester, auditor differs from
auditee, verifier differs from action owner).

## Engineering change control

Part revisions move draft, active, superseded, obsolete. Activating a
revision supersedes the previous active one, and new orders naming a
non-active registered revision are refused. Engineering changes need
a second-person approval and completed impact assessments before
implementation registers the target revision.

## Warehouse and packaging

Finished castings sit in bins with a hard capacity ceiling; putaway,
pick, move, quarantine and dispatch staging each write a movement
row. Packed units carry a unique label serial against a pack
specification; sealing requires the latest label check to match, and
dispatch requires a sealed unit.

## Calibration and measurement

Instruments carry a calibration interval and tolerance. A failed
as-found calibration quarantines the instrument and opens the impact
question over heats and inspections since the last good calibration.
Measurement studies compute equipment and appraiser variation and a
%GRR verdict against tolerance: under 10% acceptable, 10–30%
conditional, over 30% unacceptable.

## Supplier quality

Audits score in basis points and must agree with their result. The
approved supplier list gates purchase orders once a supplier has
approval records. Corrective actions follow containment, root cause,
action and verification steps, each with an evidence note. Scorecards
name missing evidence instead of inventing it.

## Training and documents

Courses certify a skill for a validity period; competency
requirements per operation block route sign-off when the named
employee is not current. Controlled documents are approved by someone
other than the owner, a new approved revision obsoletes the old, and
usage can only be recorded against the current approved revision.

## Environment, recall and risk

Waste streams and utility readings are recorded in exact integer
units over explicit periods, with targets and a per-tonne-good
report. Recall scope traces a lot, heat or material lot forward to
shipments, customers and stock, reconciling made, shipped, stocked,
quarantined and unaccounted quantities; any unaccounted quantity
fails a mock-recall drill. FMEA action priority is severity-first,
and control-plan coverage names high-priority items with no approved
control line.

## Audits, PPAP and complaints

Internal audits are scheduled by area with graded findings; major and
minor findings need an action, owner and due date, and verification
is by someone other than the owner. PPAP submissions carry the
element checklist for their level; interim approval carries an
expiry date. Customer complaints advance containment, root cause,
corrective action and verification with evidence at each step.

## Management review

`review management` rolls the quality reports into one dated signal
list: overdue calibrations, uncovered operations, document reviews,
supplier actions, stale-revision orders, FMEA actions, recall
drills, label mismatches, environmental breaches, audit actions,
unacceptable measurement systems and expiring interim approvals.
It aggregates the owning reports; it never recomputes their rules.
