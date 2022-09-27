# Commercial guide

Quotations, purchasing, shipments, invoicing and payments share the same
rules as production: money is integer cents, fractional cents are
refused, every mutation needs `--actor`, and every change is audited.

## Quotations

A rate card prices the cost build-up: material cents per kilogram, energy
milli-kWh per kilogram at a cents-per-kWh price, labour minutes per unit
at a cents-per-minute rate, and overhead in basis points. Cards are
immutable once created; retire one to stop it pricing new quotations
(existing quotations keep costing from it).

```sh
meltmark --actor sam rate-card add --code RC-1 --name Standard \
  --material-per-kg 0.80 --energy-kwh-per-kg 0.450 --energy-price-per-kwh 0.12 \
  --labour-minutes-per-unit 35 --labour-per-minute 0.90 --overhead-pct 10
meltmark --actor sam quote add --code Q-1 --customer ACME \
  --valid-until 2027-01-31 --lead-time-days 45 --rate-card RC-1
meltmark --actor sam quote line-add Q-1 --part PH-100 --alloy GJL250 \
  --quantity 100 --casting-weight-kg 12.5 --unit-price 52.00 --tooling-charge 250.00
meltmark quote costing Q-1
```

The build-up is exact: material, energy and labour are computed in
micro-cents, the subtotal rounds half-up to cents, overhead is
basis-point arithmetic rounding half-up, and the components are split
back by largest remainder so they sum to the total. Tooling charges
amortise across the line quantity the same way.

Sending a quotation freezes its lines. From `sent` it can be accepted,
rejected, or expire once its validity date has passed
(`quote expire-overdue` sweeps all of them). Accepting creates one
confirmed order per line, named `<prefix>-<line>` (prefix defaults to the
quotation code), due at acceptance plus the line lead time, falling back
to the quotation lead time. The whole accept is one transaction: an
expired quotation cannot accept, and no half-created order set survives.

`quote margin Q-1` compares the quoted cost with what production
actually absorbed: charge material split across orders by mold mass,
energy from the allocation report, and completed route minutes priced at
the rate card. Revenue is invoiced net where invoices exist, else
shipped value, else the quoted price; the basis is named in the output.

## Purchasing

Suppliers carry a lead time and payment terms. A purchase order is
drafted with lines (material kind, grade, optional alloy, mass, price
per kilogram, delivery date), sent, then received against. Each goods
receipt creates a material lot at the line price, linked to the supplier;
partial receipts accumulate and over-receipt is refused. Ferroalloy
receipts require a chemistry certificate reference and a non-empty
chemistry. The order moves `draft -> sent -> partially_received ->
received`; it can be cancelled only before any receipt.

`supplier performance` reports ordered and received value in exact
milli-cents, outstanding mass, average actual lead days, and on-time
share against line delivery dates (falling back to the order's expected
date).

## Shipments

Only QC-accepted castings ship: the lot is complete, has an accepted
inspection, and has no open nonconformance. Shippable quantity is good
castings minus what non-cancelled shipments already carry, so the same
casting cannot ship twice. Lines snapshot the unit weight; packing mass
is recorded per line, and castings, packing and gross grams are exact.
Dispatch needs at least one line; delivery follows dispatch; cancelling
a draft frees its castings.

`shipment fulfilment` shows ordered, produced, scrapped, accepted,
shipped and outstanding per order with fulfilled basis points;
`shipment backorders` lists confirmed or in-production orders still owed
castings, due-date order.

## Invoicing and payments

An invoice is drafted against a dispatched or delivered shipment, whole
or per-lot quantities, and can never exceed shipped-minus-invoiced;
voiding frees the quantities again. Prices come from the order. Tax is a
percentage converted to basis points; tax on the subtotal rounds
half-up, and line tax splits by largest remainder so lines sum to the
invoice tax. Issuing sets the due date from terms days. An invoice with
payments or applied credits cannot be voided.

Credit notes need a nonconformance code or a returns reference. Linked
to an invoice they cannot exceed its balance; applying one settles
against that invoice. Unlinked credits cannot be applied.

Payments allocate to open invoices explicitly in the order given, oldest
due date first, or proportionally to balances by largest remainder
(capped at each balance, excess redistributed oldest-first).
Overpayment stays as an unallocated balance; allocating again tops up
the same allocation rows rather than duplicating them.

`invoice ageing` buckets open balances by days past due (current,
1-30, 31-60, 61-90, over 90) per customer with totals.
`invoice statement --customer ACME` is the chronological ledger with a
running balance; draft and void invoices and unapplied credits move no
money.
