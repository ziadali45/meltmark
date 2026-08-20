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

## Commands (1238)

| Command | Purpose |
| --- | --- |
| `init` | Create the database if needed and report schema version |
| `health` | Integrity, foreign-key, schema-version and file-mode check; exit 1 if unhealthy |
| `metrics` | Prometheus text exposition of orders/heats/lots by status, open quality backlog, audit volume and schema version; scrape it or feed a textfile collector |
| `alloy add --code --name --family [--melt-temp-c] [--pour-temp-c]` | Add an alloy |
| `alloy show CODE` | Show one alloy with its chemistry |
| `alloy list [--search] [--family]` | List alloys |
| `alloy set-status CODE active\|retired` | Activate or retire an alloy |
| `alloy chemistry-set CODE --element --min --max [--target]` | Set one element range (percent) |
| `alloy chemistry-check CODE ELEMENT=PCT...` | Judge a measured composition; exit 1 if it fails |
| `alloy mix` | Melt mix by alloy and family, never-poured named |
| `alloy hardness-set CODE --min-hb --max-hb` | Set the Brinell hardness spec judged on treatment certificates |
| `customer add --code --name [--contact]` | Add a customer |
| `customer list [--search]` | List customers with order counts |
| `customer concentration` | Order book concentration by customer |
| `tooling add --code --kind pattern\|core_box --name [--alloy] [--cavities] [--material]` | Add tooling |
| `tooling list [--kind] [--status]` | List tooling |
| `tooling set-status CODE available\|maintenance\|retired` | Set tooling status |
| `pattern profile-set CODE [--location] [--purchase-cost] [--expected-castings] [--acquired-on]` | Set tooling storage and cost profile |
| `pattern profile CODE` | Show a tool with its profile |
| `pattern locations [--location]` | List tooling by storage location |
| `pattern inspect --code --tooling --kind --result --on [--next-due-on]` | Record a tooling inspection; failure moves tool to maintenance |
| `pattern inspections [--tooling] [--result]` | List tooling inspections |
| `pattern due [--as-of]` | Inspections due or never done; exit 1 if any |
| `pattern repair-open --code --tooling --description --started-on [--cost] [--vendor]` | Open a repair; tool leaves service |
| `pattern repair-finish CODE --completed-on [--final-cost] [--hold]` | Complete a repair, optionally holding the tool |
| `pattern repair-cancel CODE --reason` | Cancel an open repair |
| `pattern repairs [--tooling] [--status]` | List tooling repairs |
| `pattern dimension-define CODE --name --nominal-mm --tolerance-mm` | Declare a checked dimension |
| `pattern dimension-measure --code --tooling --name --measured-mm --on` | Measure a dimension; exit 1 if out of band |
| `pattern dimensions CODE` | List dimensions with latest readings |
| `pattern usage-record --code --tooling --castings --on [--mold]` | Record castings made with a tool |
| `pattern usage CODE` | Castings credited to a tool |
| `pattern amortisation CODE` | Tooling cost per casting and life remaining |
| `pattern retire CODE --reason` | Retire a tool with a reason |
| `pattern forecast CODE --as-of` | Project tooling life exhaustion at recorded usage rate |
| `pattern fleet-forecast --as-of [--within-days]` | All tools by projected exhaustion; exit 1 when a decision is due |
| `pattern overdue-inspections --as-of` | Tools owing an inspection; exit 1 when any |
| `pattern repair-burden` | Repair spend against purchase price; exit 1 when repairs exceed purchase |
| `pattern fleet-costs` | Fleet cost per casting, median, replacement shortlist; exit 1 if any |
| `pattern repair-by-kind` | Repair spend concentrated by tool kind |
| `pattern yield [--since] [--until]` | Piece and metal yield by pattern, worst named |
| `pattern move --code --tooling --location [--reason] [--moved-on]` | Record a tooling location movement |
| `pattern locate CODE` | Current location and movement history |
| `pattern location-report [--as-of]` | Unlocated and stale tools; exit 1 if flagged |
| `core-shop machine-add --code --name --kind [--capacity-per-hour]` | Add a core machine |
| `core-shop machines [--status]` | List core machines |
| `core-shop machine-set-status CODE available\|maintenance\|retired` | Set core machine status |
| `core-shop recipe-add --code --name --binder-kind --binder-pct [--moisture-pct]` | Add a core sand recipe |
| `core-shop recipes [--status]` | List core recipes |
| `core-shop recipe-retire CODE` | Retire a core recipe |
| `core-shop produce --code --part --good --on [--scrap] [--machine] [--recipe] [--core-box] [--sand-kg]` | Record a core production batch |
| `core-shop production CODE` | Show one production batch with defects |
| `core-shop production-list [--part] [--machine]` | List production batches |
| `core-shop defect --code --production --reason --quantity` | Classify scrap cores by reason |
| `core-shop defects [--part]` | Core defect report by reason |
| `core-shop inventory [--part]` | Cores on hand by part |
| `core-shop issue --code --part --mold --quantity --on` | Issue cores into a prepared mold |
| `core-shop check --code --mold --required --found --on [--part]` | Assembly check; exit 1 if counts differ |
| `core-shop checks [--mold] [--verdict]` | List assembly checks |
| `core-shop cover --as-of [--warn-days]` | Core stock cover at issue rate; exit 1 on low cover |
| `core-shop yield-by --by` | Core yield by machine or recipe, worst first |
| `core-shop pass-rate` | Assembly check pass rate by part |
| `core-shop capacity --demand [--shift-hours] [--shifts]` | Yield-adjusted machine capacity against demand; exit 1 if short |
| `core-shop trend` | Monthly core production, scrap share and sand per good core |
| `core-shop demand [--cores-per-casting]` | Core demand implied by open orders vs on hand |
| `campaign refractory-add --code --name --kind [--cost-per-kg]` | Add a refractory material |
| `campaign refractory-list [--status]` | List refractory materials |
| `campaign refractory-retire CODE` | Retire a refractory material |
| `campaign refractory-by-kind` | Refractory use by material kind |
| `campaign start --code --furnace --started-on [--heat-limit] [--min-thickness-mm] [--max-days]` | Start a lining campaign |
| `campaign show CODE` | Show one campaign with cost per heat |
| `campaign list [--furnace] [--status]` | List campaigns |
| `campaign use --code --campaign --material --kind --mass-kg --on [--cost]` | Record refractory used |
| `campaign lining --code --campaign --location --thickness-mm --on` | Record lining thickness |
| `campaign lining-status CODE` | Latest lining thickness by location |
| `campaign criteria CODE [--as-of]` | Judge end criteria; exit 1 if any tripped |
| `campaign forecast CODE --as-of` | Project lining minimum and heat limit dates at measured rates |
| `campaign summary` | Campaign lining life and refractory cost |
| `campaign end CODE --ended-on --reason` | End a campaign with a reason |
| `campaign power --code --furnace --kind --at [--heat] [--voltage-v] [--current-a] [--power-kw]` | Record coil/power reading |
| `spc series-add --code --name --kind [--unit] [--alloy] [--part] [--lsl] [--usl] [--target]` | Declare a control-chart series |
| `spc series-list [--kind] [--alloy] [--part]` | List SPC series |
| `spc series-retire CODE` | Retire an SPC series |
| `spc point --code --series --value --at [--source]` | Record one SPC point |
| `spc points CODE` | List points in measured order |
| `spc stats CODE` | Mean, sigma and Cp/Cpk for a series |
| `spc chart CODE` | Control limits and violations; exit 1 if out of control |
| `spc capability [--alloy] [--part]` | Capability report, worst Cpk first |
| `spc import-chemistry CODE --element` | Import spectrometer points |
| `spc import-inspection CODE --check` | Import inspection points |
| `spc drift CODE [--recent]` | Drift halves, slope and recent-window mean |
| `spc drift-report [--kind]` | Drift by series, largest shift first |
| `count create --code --kind material\|tooling\|core\|finished\|all --scheduled-on` | Schedule a count, snapshot expected quantities |
| `count show CODE` | Show a count session with lines |
| `count list [--status] [--kind]` | List count sessions |
| `count record CODE --item --counted` | Record a counted quantity |
| `count investigate CODE --item --finding` | Record a variance finding |
| `count adjust CODE --item --approver` | Apply variance with second-actor approval |
| `count accept CODE --item --approver` | Accept variance without adjusting |
| `count close CODE` | Close a fully resolved session |
| `count accuracy [--kind]` | Inventory accuracy report |
| `count schedule-create --code --kind --interval-days --first-due-on` | Create a recurring count schedule |
| `count schedule-list [--status]` | List count schedules |
| `count schedule-due [--as-of]` | Schedules due by a date |
| `count schedule-run CODE --session-code --run-on` | Run a schedule, creating its session |
| `count schedule-status CODE --status` | Pause or resume a schedule |
| `count trend [--kind]` | Accuracy by closed session with change |
| `count offenders [--min-sessions]` | Items varying in repeat sessions; exit 1 when any |
| `count shrinkage` | Net variance direction by item kind |
| `cost standard-add --code --part [--alloy] [--material] [--sand] [--lab] [--labour] [--energy] [--tooling] [--overhead-pct]` | Declare a per-casting standard |
| `cost standard-list [--part] [--status]` | List standard costs |
| `cost standard-retire CODE` | Retire a standard cost |
| `cost rates-set --code [--lab-reading] [--overhead-pct]` | Set lab and overhead rates |
| `cost rates` | Show active cost rates |
| `cost order CODE` | Full cost roll-up for an order |
| `cost lot CODE` | Allocated cost for a lot |
| `cost margin [--by customer\|alloy\|part]` | Margin report, worst first |
| `cost variance` | Standard versus actual variance |
| `cost what-if CODE [--adjust component=bp ...]` | Order cost under component adjustments |
| `cost sensitivity CODE [--step-bp]` | Rank components by cost impact |
| `quality run [--severity error\|warning\|info] [--as-of]` | Cross-entity consistency checks; exit 1 on errors |
| `quality checks` | List the checks the audit runs |
| `quality shop-summary` | Tooling, core, and campaign summary |
| `quality tooling` | Tooling utilisation and remaining life |
| `quality core-yield` | Core production yield by part |
| `quality core-defects` | Core defect pareto by reason |
| `quality campaigns` | Campaign health and heats remaining |
| `quality health --as-of` | Dated decision roll-up; exit 1 when signals present |
| `furnace add --code --name --kind --capacity-kg [--lining-limit]` | Add a furnace |
| `furnace list [--status]` | List furnaces with heat counts |
| `furnace set-status CODE available\|maintenance\|relining\|retired` | Set furnace status |
| `order add --code --customer --alloy --part --quantity --casting-weight-kg --unit-price [--tooling] [--revision] [--due-date]` | Add a casting order |
| `order show CODE` | Show one order with totals and allowed transitions |
| `order list [--status] [--search]` | List orders |
| `order book [--as-of]` | Order book due-date risk buckets and overdue orders |
| `order intake` | Monthly order intake castings, mass and value |
| `rate-card add --code --name --material-per-kg --energy-kwh-per-kg --energy-price-per-kwh --labour-minutes-per-unit --labour-per-minute [--overhead-pct]` | Add an immutable cost rate card |
| `rate-card show CODE` | Show one rate card |
| `rate-card list [--status]` | List rate cards with quotation counts |
| `rate-card retire CODE` | Retire a rate card; existing quotations keep their costing |
| `quote add --code --customer --valid-until --lead-time-days [--rate-card] [--notes]` | Draft a quotation |
| `quote line-add CODE --part --alloy --quantity --casting-weight-kg --unit-price [--tooling] [--revision] [--tooling-charge] [--lead-time-days]` | Add a priced line to a draft |
| `quote line-remove CODE LINE` | Remove a draft line, renumbering the rest |
| `quote show CODE` | Show one quotation with lines and totals |
| `quote list [--status] [--customer]` | List quotations with totals |
| `quote costing CODE` | Exact-cent cost build-up and margin against the rate card |
| `quote send CODE` | Send a draft quotation; lines freeze |
| `quote accept CODE [--order-prefix] [--as-of]` | Accept into one confirmed order per line |
| `quote reject CODE [--reason]` | Record a customer rejection |
| `quote expire CODE [--as-of]` | Expire a sent quotation past its validity date |
| `quote expire-overdue [--as-of]` | Expire every sent quotation past validity |
| `quote cancel CODE` | Withdraw a quotation before a decision |
| `quote margin CODE` | Quote-versus-actual cost and margin for an accepted quotation |
| `quote conversion [--as-of]` | Quotation win rate and won/lost value by customer |
| `supplier add --code --name [--contact] [--lead-time-days] [--payment-terms-days]` | Add a charge-material supplier |
| `supplier show CODE` | Show one supplier |
| `supplier list [--status] [--search]` | List suppliers with order and lot counts |
| `supplier set-status CODE active\\|inactive` | Activate or deactivate a supplier |
| `supplier performance [--since] [--until]` | Spend, outstanding mass, lead time and on-time share |
| `supplier delivery [--as-of]` | Delivery adherence by supplier, late and overdue lines |
| `purchase add --code --supplier [--expected-date] [--notes]` | Draft a purchase order |
| `purchase line-add CODE --kind --mass-kg [--cost-per-kg] [--grade] [--alloy] [--delivery-date]` | Add an order line |
| `purchase show CODE` | Show one purchase order with lines |
| `purchase list [--status] [--supplier]` | List purchase orders |
| `purchase send CODE [--at]` | Send a draft purchase order |
| `purchase cancel CODE` | Cancel before any receipt |
| `purchase receive CODE --line --receipt-code --lot-code --mass-kg [--cert-ref] [--chemistry ELEMENT=PCT...] [--reorder-kg] [--at]` | Receive goods into a linked material lot; ferroalloys need a certificate |
| `purchase receipts [--purchase-order]` | List goods receipts |
| `order transition CODE STATUS` | Move an order through its state machine |
| `heat add --code --furnace --alloy` | Plan a heat |
| `heat show CODE` | Show one heat with charge, cost, and yield |
| `heat list [--status] [--alloy]` | List heats |
| `heat charge-mix [--alloy]` | Charge mix composition shares by alloy |
| `heat sizes` | Heat size distribution by furnace |
| `heat charge-add CODE --kind --description --mass-kg [--cost-per-kg]` | Add charge material |
| `heat transition CODE melted\|cancelled` | Melt (consumes lining life) or cancel a heat |
| `heat outcome CODE --poured-kg --good-kg --returns-kg` | Record a pour and its mass balance |
| `heat plan-charge --total-kg KIND=PCT...` | Split a target mass by recipe percents |
| `mold add --code --order [--pattern] [--cavities] [--gating-kg] [--riser-kg]` | Prepare a mold for a confirmed order |
| `mold show CODE` | Show one mold with required metal and yield |
| `mold list [--status] [--order] [--heat]` | List molds |
| `mold yield` | Mold yield by pattern, worst first |
| `mold allocate CODE --heat HEAT` | Promise a mold's required metal from a heat's charge |
| `mold deallocate CODE` | Release a prepared mold's heat allocation |
| `mold transition CODE STATUS [--poured-kg]` | Pour (with poured mass), shake out, close, or scrap |
| `core add --code --mold [--core-box] --quantity --sand-kg --binder-kg --binder-kind` | Make a core batch |
| `core show CODE` | Show one core batch with binder share |
| `core list [--mold] [--status]` | List core batches |
| `core set-status CODE installed\|scrapped` | Install or scrap a core batch |
| `sand add --code --name --kind --moisture-min --moisture-max --permeability-min --permeability-max --green-strength-min --green-strength-max --clay-min --clay-max [--cost-per-kg]` | Register a sand batch with its test ranges (percent, AFS, kPa) |
| `sand show CODE` | Show one sand batch with its latest test and usability |
| `sand list [--kind] [--status] [--search]` | List sand batches with latest verdicts |
| `sand set-status CODE active\|quarantined\|retired` | Change a sand batch status |
| `sand test-add --code --batch --moisture --permeability --green-strength --clay [--tested-at] [--notes]` | Record a sand lab test; exit 1 when out of spec |
| `sand test-list [--batch] [--verdict]` | List sand lab tests |
| `sand event --code --batch --kind prepare\|reclaim\|discard\|adjust --mass-kg [--notes]` | Move sand stock (adjust is signed) |
| `sand consume --mold --batch --mass-kg` | Consume sand into a prepared mold; blocked when the latest test is out of spec |
| `sand mold-cost MOLD` | Sand mass and exact cost recorded for a mold |
| `sand cover --as-of [--warn-days]` | Sand stock cover at consumption rate; exit 1 on low cover |
| `sand test-health --as-of [--stale-days]` | Test freshness and in-spec rate; exit 1 on attention |
| `sand trend [--as-of]` | Property drift toward limits; exit 1 if flagged |
| `lab reading-add --code --heat --kind preliminary\|final [--taken-at] [--notes] ELEMENT=PPM...` | Record a spectrometer reading; exit 1 when it fails the alloy spec |
| `lab reading-list [--heat] [--kind]` | List spectrometer readings |
| `lab correction-plan --heat --element --grade [--recovery] [--target]` | Exact ferroalloy grams to reach target (percent) |
| `lab correction-record --code --heat --element --grade [--recovery] [--target]` | Record the planned correction addition as made |
| `lab decide --code --heat --decision released\|held [--reason]` | Release or hold a heat on its final reading |
| `lab status HEAT` | Lab status; exit 1 when pouring is blocked |
| `lab certificate CODE [--lot]` | Certificate of analysis for a heat, or for a lot's heat |
| `lab capability [--alloy]` | Chemistry capability by alloy element; exit 1 if incapable |
| `employee add --code --name --role --rate-per-minute [--hired-on]` | Add an employee |
| `employee show CODE` | Show one employee with certified skills |
| `employee list [--role] [--status]` | List employees |
| `employee set-status CODE active\|inactive` | Change an employee status |
| `employee certify CODE --skill [--level] [--until]` | Grant or renew a certified skill |
| `shift add --code --name --start HH:MM --end HH:MM` | Add a shift (may wrap midnight) |
| `shift list` | List shifts with durations |
| `shift roster --code --employee --shift --date` | Roster an employee for a date |
| `shift roster-list [--date] [--employee]` | List roster entries |
| `labour book --code --employee --target-kind --target --minutes --date [--step]` | Book labour minutes with overtime costing |
| `labour list [--employee] [--target-kind] [--date]` | List labour bookings |
| `labour order-cost ORDER` | Labour minutes and exact cost booked to an order |
| `labour report [--from] [--to]` | Labour by employee and target over a date range |
| `safety incident-add --code --kind --severity --description [--occurred-at] [--location] [--employee]` | Record an incident or near miss |
| `safety incident-list [--status] [--kind]` | List incidents |
| `safety incident-update CODE STATUS [--corrective-action]` | Investigate or close an incident |
| `safety permit-add --code --name --kind --valid-from --expires-on [--issuer] [--asset-kind] [--asset-code]` | Register a permit |
| `safety permit-list [--as-of] [--kind]` | List permits with expiry states |
| `safety permit-set-status CODE active\|suspended\|revoked` | Change a permit status |
| `safety emissions-add --code --pollutant --measured --limit [--unit] [--permit] [--taken-at]` | Record emissions vs limit; exit 1 when over |
| `safety inspection-schedule --code --equipment-kind --equipment --due-on` | Schedule a PPE/equipment inspection |
| `safety inspection-complete CODE pass\|fail [--inspected-on] [--inspector] [--notes]` | Complete an inspection |
| `safety inspection-list [--as-of] [--overdue-only]` | List inspections; exit 1 when any overdue |
| `safety report [--as-of]` | Open incidents, permit alerts, emissions, overdue inspections |
| `return authorise --code --shipment --reason [--invoice] [--notes] LOT=QTY...` | Authorise a customer return |
| `return show CODE` | Show one return with its lines |
| `return list [--status] [--customer]` | List customer returns |
| `return receive CODE LOT=QTY...` | Record received quantities |
| `return disposition CODE --lot --disposition [--credit-note]` | Disposition one lot: rework, scrap, credit or restock |
| `return close CODE` | Close a fully dispositioned return |
| `return reject CODE --reason` | Reject an authorised return |
| `return report` | Return rate by customer and alloy |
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
| `lot queue [--as-of]` | Finishing queue depth, ageing and bottleneck step |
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
| `plan coverage` | Inspection plan coverage of live part numbers |
| `plan set-status CODE STATUS` | Activate or retire a plan; retired checks are frozen |
| `inspection open --code --lot --plan` | Open an inspection of a lot against a matching plan |
| `inspection record CODE --check [--measured-mm \| --measured-hb \| --verdict] [--note]` | Record one result; numeric checks are judged against plan limits |
| `inspection decide CODE accepted\|rejected [--reason]` | Accept only complete all-passing inspections; rejection needs a reason |
| `inspection show CODE` | Show one inspection with results and its order/heat/mold/lot chain |
| `inspection list [--status] [--lot]` | List inspections |
| `inspection outcomes` | Inspection acceptance by plan, worst first |
| `ncr raise --code --lot --reason --severity --description [--inspection]` | Raise a nonconformance against a lot |
| `ncr show CODE` | Show one nonconformance |
| `ncr list [--status] [--lot]` | List nonconformances |
| `ncr ageing [--as-of]` | Open NCR ageing buckets and closure performance |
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
| `energy trend` | Monthly heat-energy intensity with change |
| `energy asset-share` | Energy and cost share by asset |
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
| `shipment add --code --customer [--carrier] [--reference]` | Draft a shipment |
| `shipment line-add CODE --lot --quantity [--packing-kg]` | Add QC-accepted castings from a lot |
| `shipment show CODE` | Show one shipment with exact gram weights and value |
| `shipment list [--status] [--customer]` | List shipments |
| `shipment dispatch CODE [--at]` | Dispatch a drafted shipment |
| `shipment deliver CODE [--at]` | Confirm delivery |
| `shipment cancel CODE` | Cancel a draft shipment, freeing its castings |
| `shipment fulfilment [--as-of]` | Ordered vs produced vs accepted vs shipped per order |
| `shipment backorders [--as-of]` | Orders still owed castings, most overdue first |
| `shipment on-time` | Customer on-time delivery against order due dates |
| `invoice add --code --shipment [--tax-pct] [--quantities LOT=QTY...]` | Draft an invoice; never more than shipped |
| `invoice show CODE` | Show one invoice with lines and balance |
| `invoice list [--status] [--customer]` | List invoices with balances |
| `invoice issue CODE [--issued-at] [--terms-days]` | Issue a draft invoice with a due date |
| `invoice void CODE` | Void an invoice no money moved against |
| `invoice ageing [--as-of]` | Open balances bucketed by days overdue |
| `invoice statement --customer` | Customer ledger with running balance |
| `credit add --code --customer --amount --reason [--invoice] [--ncr] [--return-ref]` | Raise a credit note; needs an NCR or returns reference |
| `credit show CODE` | Show one credit note |
| `credit list [--status] [--customer]` | List credit notes |
| `credit apply CODE` | Apply a credit note to its invoice |
| `credit void CODE` | Void an unapplied credit note |
| `payment add --code --customer --amount [--received-at] [--method] [--reference]` | Record a customer payment |
| `payment show CODE` | Show one payment with allocations |
| `payment list [--customer]` | List payments with unallocated balances |
| `payment allocate CODE [--mode oldest\\|proportional] [--invoices CODE...]` | Allocate to open invoices |
| `schedule book --code --kind --starts-at --ends-at [--asset-kind --asset] [--heat] [--cycle] [--work-order] [--title]` | Book a heat, cycle, pour or maintenance window; overlaps refused |
| `schedule show CODE` | Show one booking with its reschedule history |
| `schedule list [--asset] [--kind] [--since] [--until]` | Calendar entries in a window |
| `schedule reschedule CODE --starts-at --ends-at --reason` | Move a planned booking, keeping the old window |
| `schedule cancel CODE` | Cancel a planned booking, freeing the window |
| `schedule done CODE` | Mark a booking done |
| `schedule risk [--as-of] [--steps-per-day] [--melt-lead-days]` | Due-date risk for open orders |
| `schedule heat-sequence [--furnace]` | Planned heats reordered to cut alloy changeovers, minutes saved |
| `schedule campaign --furnace --heats-per-day` | Days to clear planned heats; exit 1 on lining shortfall |
| `schedule melt-shop --since --until` | Furnace utilisation, unscheduled planned heats, alloy changeovers |
| `report summary` | Counts, open order value, yield by alloy, furnace use |
| `report yield-scrap [--since] [--until]` | Good vs scrap castings and mass by alloy, lots shaken out in `[since, until)` |
| `report wip` | Lots and good castings waiting at each finishing route step |
| `report scrap-cost --rate-card [--group-by reason\\|alloy\\|period] [--since] [--until]` | Scrap material, energy and labour cost |
| `report rework-cost --rate-card [--since] [--until]` | Rework attempts, minutes and labour cost by step |
| `report first-pass-yield` | Monthly first-pass yield trend |
| `report wip-ageing [--as-of]` | In-route lots bucketed by days since shakeout |
| `report utilisation` | Furnace, ladle and treatment-unit use with lining wear |
| `report trace --heat CODE \| --lot CODE \| --order CODE` | Full order -> heat -> pour -> mold -> lot -> treatment/inspection/NCR chain |
| `report traceability` | Lot traceability completeness; exit 1 if lots lack heat |
| `report heat-yield` | Metal yield per heat; exit 1 if below floor |
| `audit list [--entity] [--code] [--actor-filter] [--limit]` | Audit entries, newest first |
| `export [--out PATH]` | Export a JSON bundle |
| `import PATH` | Import a JSON bundle; partial import exits 1 |
| `backup PATH` | Back up the database to a new `0600` file |
| `engineering revision-add --code --part --revision [--description] [--serial-cut-in]` | Register a draft part revision |
| `engineering revision-list [--part] [--status]` | List part revisions |
| `engineering revision-show CODE` | Show one part revision |
| `engineering revision-activate CODE [--effective-from] [--serial-cut-in]` | Activate a draft revision, superseding the previous |
| `engineering revision-obsolete CODE` | Withdraw a revision |
| `engineering revision-current PART [--as-of]` | Revision in force for a part |
| `engineering change-add --code --title --part --to-revision --reason [--kind] [--from-revision] [--requested-by]` | Open a change request or order |
| `engineering change-list [--status] [--part]` | List engineering changes |
| `engineering change-show CODE` | Show a change with its impacts |
| `engineering change-transition CODE STATUS [--approved-by] [--decision-reason] [--effective-from] [--serial-cut-in]` | Submit, approve, reject or cancel a change |
| `engineering change-implement CODE [--effective-from] [--serial-cut-in]` | Implement an approved change |
| `engineering impact-add --code --change --area --detail [--disposition] [--owner]` | Record a change impact |
| `engineering impact-complete CODE [--completed-by]` | Close a change impact |
| `engineering impact-report CODE` | Impact picture for one change |
| `engineering report [--as-of]` | Engineering change report |
| `warehouse bin-add --code --capacity [--zone] [--aisle] [--level]` | Create a warehouse bin |
| `warehouse bin-list [--status] [--zone]` | List bins with utilisation |
| `warehouse bin-set-status CODE STATUS` | Block, reactivate or retire a bin |
| `warehouse putaway --code --part --quantity --bin [--revision] [--lot] [--unit-cost] [--received-on]` | Put finished castings into a bin |
| `warehouse stock-list [--part] [--revision] [--status] [--bin]` | List finished stock |
| `warehouse stock-show CODE` | Show a stock line and its movements |
| `warehouse move CODE --to-bin --movement` | Move a stock line to another bin |
| `warehouse pick CODE --quantity --movement [--notes]` | Pick castings off the shelf |
| `warehouse quarantine CODE --movement` | Quarantine a stock line |
| `warehouse release CODE --movement` | Release a quarantined stock line |
| `warehouse stage --code --shipment --stock --quantity [--staged-on]` | Stage stock for a draft shipment |
| `warehouse staging-list [--shipment] [--status]` | List dispatch staging |
| `warehouse staging-cancel CODE` | Release a staging reservation |
| `warehouse staging-dispatch CODE` | Dispatch staged castings off the shelf |
| `warehouse ageing [--as-of]` | Finished stock ageing buckets |
| `warehouse report [--as-of]` | Warehouse capacity and stock report |
| `warehouse abc` | ABC value classification of finished stock for cycle-count targeting |
| `warehouse velocity` | Stock movement velocity by month and kind |
| `warehouse cover` | Finished stock cover against open orders by part |
| `calibration instrument-add --code --name --kind --tolerance --interval-days [--unit] [--serial] [--location] [--last-calibrated-on]` | Register an instrument |
| `calibration instrument-list [--kind] [--status] [--as-of]` | List instruments with due states |
| `calibration instrument-show CODE [--as-of]` | Show one instrument |
| `calibration instrument-set-status CODE STATUS` | Quarantine, reactivate or retire an instrument |
| `calibration record --code --instrument --reference --as-found [--as-left] [--calibrated-on] [--provider] [--certificate] [--notes]` | Record a calibration; exit 1 on fail |
| `calibration history CODE` | Calibration history for an instrument |
| `calibration impact CODE` | Records suspect since last good calibration |
| `calibration report [--as-of]` | Calibration due report |
| `supplier-quality audit-add --code --supplier --score --result [--audited-on] [--auditor] [--findings] [--next-due-on]` | Record a supplier audit |
| `supplier-quality audit-list [--supplier] [--result]` | List supplier audits |
| `supplier-quality approve --code --supplier [--scope] [--status] [--approved-on] [--expires-on] [--approved-by] [--reason]` | Add a supplier to the approved list |
| `supplier-quality approval-set-status CODE STATUS [--reason]` | Change an approval standing |
| `supplier-quality approved-list [--as-of]` | The approved supplier list |
| `supplier-quality corrective-open --code --supplier --title --issue [--owner] [--due-on] [--opened-on]` | Open an 8D corrective action |
| `supplier-quality corrective-advance CODE STATUS [--note] [--on]` | Advance a corrective action |
| `supplier-quality corrective-list [--supplier] [--status]` | List corrective actions |
| `supplier-quality corrective-show CODE` | Show one corrective action |
| `supplier-quality scorecard SUPPLIER [--as-of]` | Delivery, quality and price scorecard |
| `supplier-quality report [--as-of]` | Supplier quality report |
| `training course-add --code --title --skill --validity-days [--provider]` | Create a training course |
| `training course-list [--skill] [--status]` | List training courses |
| `training course-set-status CODE STATUS` | Retire or reactivate a course |
| `training record --code --employee --course [--completed-on] [--result] [--score] [--trainer]` | Record an employee completing a course |
| `training require --code --operation --course` | Require a course for an operation |
| `training requirements [--operation]` | List competency requirements |
| `training status EMPLOYEE OPERATION [--as-of]` | One employee against an operation |
| `training matrix [--as-of]` | Competency matrix for all employees |
| `training plan [--as-of] [--horizon-days]` | Training due within the horizon |
| `document add --code --number --revision --title --kind [--owner] [--review-due-on]` | Draft a controlled document revision |
| `document list [--kind] [--status]` | List controlled documents |
| `document show CODE` | Show a document with approvals and links |
| `document current NUMBER` | Current approved revision of a number |
| `document approve CODE --approver --approval-code [--decision] [--decided-on] [--notes] [--review-due-on]` | Approve or reject a draft revision |
| `document withdraw CODE` | Withdraw a document revision |
| `document link --code --document --link-kind --link-ref` | Link a document to a step, part or operation |
| `document for LINK_KIND LINK_REF [--all]` | Documents linked to a step, part or operation |
| `document use --code --document --used-by [--context] [--used-on]` | Record usage of the current revision |
| `document report [--as-of]` | Document review and usage report |
| `environment waste-add --code --stream --quantity-kg --disposal-method [--disposal-cost-cents] [--contractor] [--manifest-ref] [--recorded-on]` | Record a waste consignment |
| `environment waste-list [--stream] [--since] [--until]` | List waste consignments |
| `environment utility-add --code --utility --quantity --unit --period-start --period-end [--cost-cents] [--meter]` | Record utility usage for a period |
| `environment utility-list [--utility] [--since]` | List utility readings |
| `environment target-set --code --metric --limit [--unit] [--period]` | State an environmental target |
| `environment report --since --until` | Environmental report for a period |
| `recall scope SCOPE_KIND SCOPE_REF` | Forward trace and reconciliation for a scope |
| `recall drill-start --code --scope-kind --scope-ref [--started-at]` | Open a mock-recall drill |
| `recall drill-complete CODE [--findings] [--completed-at]` | Close a drill with reconciliation |
| `recall drill-list [--status]` | List recall drills |
| `recall report` | Recall drill history and pass rate |
| `fmea study-add --code --part --title [--revision] [--owner]` | Draft an FMEA study |
| `fmea study-list [--part] [--status]` | List FMEA studies |
| `fmea study-show CODE` | Show a study with scored items |
| `fmea item-add --code --study --step --failure-mode --effect --cause --severity --occurrence --detection [--prevention-control] [--detection-control] [--action] [--action-owner] [--action-due-on]` | Add a scored failure mode |
| `fmea action-close CODE --severity --occurrence --detection` | Close an action with revised scores |
| `fmea study-approve CODE --approved-by [--approved-on]` | Approve an FMEA study |
| `fmea report [--as-of]` | Open and overdue FMEA actions |
| `fmea plan-add --code --part --title [--revision] [--owner]` | Draft a control plan |
| `fmea plan-list [--part] [--status]` | List control plans |
| `fmea plan-show CODE` | Show a control plan with lines |
| `fmea line-add --code --plan --step --characteristic --specification --method [--sample-size] [--frequency] [--reaction-plan] [--fmea-item]` | Add a control-plan line |
| `fmea plan-approve CODE --approved-by [--approved-on]` | Approve a control plan |
| `fmea coverage PART` | High-priority items without control lines |
| `packaging spec-add --code --part --kind --units-per-pack [--customer] [--tare-kg] [--max-gross-kg] [--label-template]` | Add a pack specification |
| `packaging spec-list [--part] [--status]` | List pack specifications |
| `packaging spec-status CODE STATUS` | Activate or retire a pack spec |
| `packaging pack --code --spec --quantity --label-serial [--lot] [--gross-kg] [--packed-on]` | Pack castings into a labelled unit |
| `packaging unit-list [--status] [--lot]` | List packed units |
| `packaging unit-show CODE` | Show a packed unit with label checks |
| `packaging label-check --code --unit [--scanned-serial] [--result] [--checked-by] [--checked-on] [--notes]` | Record a label verification scan |
| `packaging seal CODE` | Seal a packed unit |
| `packaging dispatch CODE --shipment` | Dispatch a sealed unit |
| `packaging report` | Packaging and label report |
| `review management [--as-of]` | Management review signal roll-up |
| `internal-audit schedule --code --area --title --auditor --scheduled-on [--auditee] [--scope]` | Schedule an internal audit |
| `internal-audit list [--area] [--status]` | List internal audits |
| `internal-audit show CODE` | Show an audit with findings |
| `internal-audit start CODE` | Start a scheduled audit |
| `internal-audit finding --code --audit --grade --description [--clause] [--evidence] [--action] [--owner] [--due-on]` | Record an audit finding |
| `internal-audit complete CODE [--completed-on]` | Complete an audit |
| `internal-audit verify CODE --verified-by [--verified-on]` | Verify a finding closed |
| `internal-audit report [--as-of]` | Audit programme report |
| `internal-audit next [--as-of]` | Next scheduled audit per area |
| `msa study --code --instrument --characteristic --tolerance [--kind] [--unit] [--studied-on]` | Open a measurement study |
| `msa list [--instrument] [--verdict]` | List measurement studies |
| `msa show CODE` | Show a study with readings |
| `msa reading --code --study --part --operator --trial --reading` | Record one study reading |
| `msa analyse CODE` | Close a study with its verdict |
| `msa report` | Measurement system report |
| `ppap create --code --part --customer [--level] [--revision] [--reason]` | Open a PPAP submission |
| `ppap list [--part] [--customer] [--disposition]` | List PPAP submissions |
| `ppap show CODE` | Show a submission with elements |
| `ppap element --code --submission --element [--status] [--reference] [--notes]` | Record one PPAP element |
| `ppap submit CODE [--submitted-on]` | Submit to the customer |
| `ppap disposition CODE --verdict --by [--on] [--interim-until] [--notes]` | Record the customer disposition |
| `ppap report [--as-of]` | PPAP report |
| `ppap supplier-link --code --supplier --scope [--submission] [--part] [--due-on] [--reference]` | Require supplier PPAP evidence |
| `ppap supplier-links [--supplier] [--status] [--as-of]` | List supplier PPAP links with cover state |
| `ppap supplier-link-status CODE STATUS [--on] [--expires-on]` | Move a supplier link; approval needs receipt first |
| `ppap supplier-report [--as-of] [--within-days]` | Overdue, expiring, uncovered suppliers; exit 1 if flagged |
| `complaint raise --code --customer --title [--source] [--severity] [--part] [--lot] [--description] [--quantity] [--received-on] [--response-due-on] [--owner]` | Raise a customer complaint |
| `complaint list [--customer] [--status] [--severity]` | List customer complaints |
| `complaint show CODE` | Show one complaint |
| `complaint advance CODE --step --evidence [--closed-on]` | Advance one complaint step |
| `complaint report [--as-of]` | Complaint report |
| `lpa check --code --layer --area --auditor [--checked-on]` | Record a layered audit check |
| `lpa list [--layer] [--area]` | List layered audit checks |
| `lpa show CODE` | Show a check with items |
| `lpa item --code --check --question --result [--correction]` | Judge one layered audit item |
| `lpa report [--as-of]` | Layered audit report |
| `lpa schedule-set --code --layer --area --frequency-days --next-due-on [--auditor-role]` | Set an audit schedule for a layer and area |
| `lpa schedule-complete --code --schedule [--completed-on] [--check]` | Complete a scheduled audit |
| `lpa schedule-deactivate CODE` | Deactivate an audit schedule |
| `lpa due [--as-of]` | Audits due or overdue |
| `lpa question-add --code --layer --question [--area]` | Add a standard audit question |
| `lpa question-list [--layer] [--area]` | List standard audit questions |
| `lpa schedule-report [--as-of]` | Schedule compliance and escalation |
| `lpa effectiveness` | Correction effectiveness and repeat failures; exit 1 if still failing |
| `lpa detection [--as-of]` | Findings by layer and area, silent layers named |
| `apqp programme-add --code --part --customer --title [--revision] [--owner] [--sop-on]` | Open an APQP programme |
| `apqp programme-list [--status] [--phase] [--customer]` | List APQP programmes |
| `apqp programme-show CODE` | Show a programme with phase progress |
| `apqp programme-set-status CODE STATUS` | Hold, resume, complete or cancel a programme |
| `apqp deliverable-add --code --programme --phase --title [--owner] [--due-on]` | Add a phase deliverable |
| `apqp deliverable-list [--programme] [--phase] [--status]` | List deliverables |
| `apqp deliverable-start CODE` | Start a pending deliverable |
| `apqp deliverable-close CODE --outcome --evidence [--completed-on]` | Complete or waive a deliverable |
| `apqp gate --code --programme --decision --reviewer [--reviewed-on] [--conditions]` | Gate-review the current phase |
| `apqp milestone-add --code --programme --title --planned-on [--forecast-on]` | Add a timing-plan milestone |
| `apqp milestone-list [--programme]` | List milestones with slippage |
| `apqp milestone-reforecast CODE --forecast-on` | Move a milestone forecast |
| `apqp milestone-complete CODE [--actual-on]` | Land a milestone |
| `apqp readiness-add --code --programme --area --title [--owner] [--due-on]` | Add a launch readiness item |
| `apqp readiness-list [--programme] [--status]` | List launch readiness items |
| `apqp readiness-close CODE --outcome --evidence [--closed-on]` | Mark a readiness item ready or waived |
| `apqp report [--as-of]` | APQP overdue and slippage report |
| `quality-cost record --code --category --amount --incurred-on [--subcategory] [--customer] [--part] [--source-ref] [--notes]` | Record a quality cost entry |
| `quality-cost list [--period] [--category] [--customer] [--status]` | List quality cost entries |
| `quality-cost show CODE` | Show one quality cost entry |
| `quality-cost void CODE --reason` | Void an entry with a reason |
| `quality-cost target-set --code --period --category --target` | Set a monthly bucket target |
| `quality-cost report --period [--sales]` | Monthly cost-of-quality report |
| `quality-cost by-customer [--period]` | Failure cost by customer |
| `quality-cost trend [--months]` | Conformance against failure trend |
| `energy-mgmt budget-set --code --asset-kind --asset --period --budget-kwh [--target-kwh-per-tonne]` | Set a monthly asset energy budget |
| `energy-mgmt budget-list [--period] [--asset]` | List energy budgets |
| `energy-mgmt variance --period` | Budget variance and alerts |
| `energy-mgmt intensity --period` | Asset intensity against target |
| `energy-mgmt trend [--months]` | kWh per tonne trend |
| `energy-mgmt review-open --code --period --reviewer [--reviewed-on] [--summary]` | Open a periodic energy review |
| `energy-mgmt review-show CODE` | Show a review with actions |
| `energy-mgmt action-add --code --review --title [--owner] [--due-on] [--saving-kwh]` | Add a review action |
| `energy-mgmt action-close CODE --outcome --evidence` | Close a review action |
| `energy-mgmt review-close CODE` | Close a review with no open actions |
| `energy-mgmt report --period [--as-of]` | Energy management report |
| `supplier-dev plan-add --code --supplier --title [--objective] [--owner] [--target-on]` | Open a development plan |
| `supplier-dev plan-list [--supplier] [--status]` | List development plans |
| `supplier-dev plan-set-status CODE STATUS` | Activate, complete or cancel a plan |
| `supplier-dev visit-record --code --supplier --visited-on --visitor --purpose --outcome [--findings] [--next-visit-on]` | Record a supplier visit |
| `supplier-dev visit-list [--supplier] [--outcome]` | List supplier visits |
| `supplier-dev project-add --code --supplier --title [--plan] [--baseline] [--target] [--owner] [--due-on]` | Add an improvement project |
| `supplier-dev project-list [--supplier] [--status]` | List improvement projects |
| `supplier-dev project-set-status CODE STATUS [--result] [--completed-on]` | Move an improvement project |
| `supplier-dev phase-out-start --code --supplier --reason [--notice-on] [--last-order-on] [--replacement] [--stock-cover-days] [--notes]` | Start phasing a supplier out |
| `supplier-dev phase-out-set-status CODE STATUS [--as-of]` | Move a phase-out |
| `supplier-dev report [--as-of]` | Supplier development report |
| `planning profile-set --code --part --charge-kg [--yield-pct] [--cores-per-casting]` | Set a part charge profile |
| `planning profile-line --code --part --material-kind --share-pct` | Set a material share on a profile |
| `planning profile-list` | List charge profiles |
| `planning profile-show PART` | Show one charge profile |
| `planning mrp-run --code [--horizon-days] [--as-of] [--notes]` | Explode open orders into requirements |
| `planning run-list [--status]` | List MRP runs |
| `planning run-show CODE` | Show an MRP run with requirements |
| `planning run-set-status CODE STATUS` | Firm or cancel a draft MRP run |
| `planning shortages [--run]` | Shortages from a run or latest firmed |
| `capacity resource-set --code --kind --hours-per-day --days-per-week [--asset] [--efficiency-pct]` | Set a resource calendar |
| `capacity resource-list [--kind]` | List resource calendars |
| `capacity routing-set --code --part --kind --minutes [--setup-minutes]` | Set routing minutes for a part |
| `capacity routing-show PART` | Show a part routing |
| `capacity scenario-create --code --name --horizon-days` | Create a capacity scenario |
| `capacity demand-add --code --scenario --part --quantity [--due]` | Add demand to a scenario |
| `capacity scenario-list [--status]` | List capacity scenarios |
| `capacity scenario-show CODE` | Show a scenario with evaluation |
| `capacity scenario-evaluate CODE [--as-of]` | Evaluate required vs available |
| `capacity scenario-clone CODE --new-code [--scale-pct]` | Clone a scenario with scaled demand |
| `capacity scenario-archive CODE` | Archive a scenario |
| `scorecard create --code --customer --period` | Create a monthly scorecard |
| `scorecard metric-set --code --card --metric --score-pct --weight-pct [--note]` | Score one metric on a card |
| `scorecard publish CODE [--published-on]` | Publish a complete scorecard |
| `scorecard show CODE` | Show a scorecard with grade |
| `scorecard list [--customer] [--status]` | List scorecards |
| `scorecard action-add --code --card --description [--owner] [--due]` | Add an improvement action |
| `scorecard action-close CODE STATUS [--evidence]` | Close an improvement action |
| `scorecard trend CUSTOMER` | Published score trend for a customer |
| `scorecard report [--as-of]` | Latest grades and overdue actions |
| `warranty register --code --customer --part --failure-mode --quantity [--reported-on] [--heat]` | Register a warranty claim |
| `warranty decide CODE STATUS [--confirmed] [--cost] [--resolution] [--closed-on]` | Move a claim through investigation |
| `warranty show CODE` | Show one warranty claim |
| `warranty list [--status] [--customer]` | List warranty claims |
| `warranty pareto` | Failure-mode pareto of accepted claims |
| `warranty trend [--months]` | Monthly claim trend |
| `warranty report [--as-of]` | Warranty totals, pareto and stale claims |
| `containment plan-create --code --customer --part --reason --exit-quantity [--exit-defect-pct] [--started-on] [--review-on]` | Open a containment plan |
| `containment inspect --code --plan --quantity [--defects] [--escapes] [--inspected-on] [--inspector]` | Record a containment inspection |
| `containment exit CODE [--exited-on]` | Exit containment when criteria are met |
| `containment extend CODE --reason --review-on` | Extend containment with a reason |
| `containment show CODE` | Show a containment plan |
| `containment list [--status]` | List containment plans |
| `containment report [--as-of]` | Open plans, exit-ready and overdue reviews |
| `oee shift-record --code --asset --shift-on --planned-minutes --ideal-cycle-seconds [--total] [--good]` | Record a shift for OEE |
| `oee downtime-record --code --asset --category --reason --started-at [--ended-at] [--minutes] [--note]` | Record a downtime event |
| `oee downtime-close CODE [--ended-at]` | Close an open downtime event |
| `oee shift-show CODE` | Show OEE for one shift |
| `oee shift-list [--asset]` | List shifts with OEE |
| `oee pareto [--asset]` | Downtime pareto by reason |
| `oee report [--asset]` | OEE report with open downtime |
| `heat-treatment qualify --code --asset --cycle --setpoint-c --tolerance-c --qualified-on --expires-on` | Qualify a furnace for a cycle |
| `heat-treatment survey --code --qualification --kind --measured-min-c --measured-max-c [--surveyed-on] [--surveyor]` | Record a TUS or SAT survey |
| `heat-treatment withdraw CODE` | Withdraw a qualification |
| `heat-treatment show CODE` | Show a qualification with surveys |
| `heat-treatment list [--asset] [--status]` | List qualifications |
| `heat-treatment check --asset --cycle [--as-of]` | Check a furnace may run a cycle |
| `heat-treatment report [--as-of] [--warn-days]` | Suspended, expiring and expired qualifications |
| `refractory start --code --asset-kind --asset --material --rated-heats --initial-thickness-mm --min-thickness-mm [--installed-on] [--install-cost]` | Start a lining campaign |
| `refractory list [--asset] [--status]` | List lining campaigns |
| `refractory show CODE` | Show a campaign with wear and patches |
| `refractory wear-check --code --campaign --zone --thickness-mm [--checked-on] [--inspector] [--note]` | Record a zone thickness reading |
| `refractory patch --code --campaign --kind --zone [--patched-on] [--material-kg] [--life-extension-heats] [--cost] [--note]` | Record a lining patch |
| `refractory end CODE --outcome [--ended-on] [--reason]` | Close a campaign |
| `refractory forecast CODE` | Wear-rate forecast per zone |
| `refractory report [--warn-bp]` | Lining end-of-life report |
| `validation create --code --process --kind [--part] [--asset] [--supersedes]` | Create a validation protocol |
| `validation criterion-add --code --protocol --name --kind [--limit-low] [--limit-high] [--unit]` | Declare an acceptance criterion |
| `validation show CODE` | Show a protocol with criteria and runs |
| `validation list [--process] [--status]` | List validation protocols |
| `validation run --code --protocol [--measure NAME=VALUE] [--run-on] [--operator] [--note]` | Record a measured run |
| `validation approve CODE --approver --expires-on [--approved-on]` | Approve after a passing run |
| `validation withdraw CODE --reason` | Withdraw a protocol |
| `validation report [--as-of] [--warn-days]` | Validation expiry report |
| `handover create --code --shift-on --outgoing --incoming [--outgoing-lead]` | Open a shift handover |
| `handover item-add --code --handover --area --title [--severity] [--detail]` | Add an open item |
| `handover show CODE` | Show a handover with items |
| `handover list [--shift-on] [--status]` | List handovers |
| `handover acknowledge CODE --incoming-lead` | Incoming lead takes ownership |
| `handover resolve CODE --resolution` | Resolve an item |
| `handover carry CODE --to` | Carry an item into a later handover |
| `handover close CODE` | Close a settled handover |
| `handover report [--as-of]` | Unclosed and urgent handover report |
| `carbon factor-set --code --asset-kind --source --factor-g-per-kwh --effective-from [--note]` | Declare a dated emission factor |
| `carbon factor-list [--asset-kind]` | List emission factors |
| `carbon target-set --code --period --target-kg-per-tonne [--note]` | Set a monthly intensity target |
| `carbon report --period` | Monthly CO2 report |
| `agreement add --code --customer --title --effective-from [--effective-to] [--part] [--review-due-on] [--owner]` | Draft a customer quality agreement |
| `agreement show CODE` | Show one agreement with clauses and reviews |
| `agreement list [--customer] [--status]` | List agreements with clause and review counts |
| `agreement clause-add CODE --clause-code --kind [--limit] [--description]` | Add a clause to a draft agreement; measurable kinds need a limit |
| `agreement transition CODE draft\|active\|expired\|superseded` | Activate (needs a clause), expire or supersede an agreement |
| `agreement review CODE --review-code --reviewed-on --reviewer --outcome [--measured-ppm] [--notes]` | Record a review judged against the ppm clause |
| `agreement coverage --customer [--part] [--on]` | Whether an active agreement covers the customer/part; exit 1 if not |
| `agreement report [--as-of] [--within-days]` | Expiring agreements, reviews due, breaches, uncovered customers; exit 1 if flagged |
| `pareto scrap [--group-by reason\|step\|alloy\|part\|customer] [--since] [--until]` | Scrap Pareto with share/cumulative bp and vital few |
| `pareto rework [--group-by step\|reason] [--since] [--until]` | Rework Pareto ranked by minutes |
| `pareto trend [--months]` | Monthly scrap by reason, share movement between window halves |
| `uncertainty add --code --instrument --measurand --measured-on [--coverage-k] [--notes]` | Open an uncertainty budget for an instrument |
| `uncertainty show CODE` | Show one budget evaluated (combined, expanded, TUR) |
| `uncertainty list [--instrument]` | List budgets evaluated, newest first |
| `uncertainty component-add CODE --component-code --source --distribution --half-width-milli [--basis]` | Add one component; one per source |
| `uncertainty report` | Latest budget per instrument judged; exit 1 if inadequate or missing |
| `characteristic add --code --part --name --class --control-method --reaction-plan [--specification] [--source]` | Declare a special characteristic |
| `characteristic show CODE` | Show one special characteristic |
| `characteristic list [--part] [--class] [--status]` | List special characteristics |
| `characteristic set-status CODE STATUS` | Activate or retire a characteristic |
| `characteristic report` | Coverage by part/class; ordered parts without critical; exit 1 if any |
| `csr add --code --customer --category --requirement [--source-document] [--review-due-on]` | Record a customer-specific requirement |
| `csr show CODE` | Show one requirement |
| `csr list [--customer] [--status]` | List requirements |
| `csr advance CODE STATUS [--implementation] [--reviewed-on]` | Implement, verify or waive |
| `csr report [--as-of]` | Unimplemented and overdue CSRs; exit 1 if any |
| `fai add --code --part --reason [--tooling] [--notes]` | Open a first-article inspection |
| `fai show CODE` | Show an inspection with dimension verdicts |
| `fai dimension-add CODE --dimension-code --name --nominal-um --tolerance-um [--characteristic]` | Declare a dimension |
| `fai measure CODE --measured-um` | Record a measured dimension |
| `fai dispose CODE DISPOSITION --by [--on] [--notes]` | Accept, reject or conditionally accept |
| `fai report` | Open inspections; ordered parts without accepted FAI; exit 1 if any |
| `eight-d open --code --title [--customer] [--part] [--opened-on] [--due-on]` | Open an 8D report |
| `eight-d show CODE` | Show a report with disciplines |
| `eight-d assign CODE DISCIPLINE --owner [--due-on]` | Assign a discipline owner |
| `eight-d complete CODE DISCIPLINE --evidence [--completed-on]` | Complete a discipline |
| `eight-d close CODE [--closed-on]` | Close when every discipline is complete |
| `eight-d report [--as-of]` | Open reports, ageing, overdue disciplines; exit 1 if any |
| `claim add --code --supplier --category --description --claimed-cents [--opened-on] [--reference]` | Draft a cost-recovery claim |
| `claim show CODE` | Show one claim |
| `claim list [--supplier] [--status]` | List claims |
| `claim advance CODE STATUS [--recovered-cents] [--on]` | Submit, accept, reject or settle |
| `claim report [--as-of]` | Outstanding claims and recovery rate; exit 1 if outstanding |
| `deviation add --code --customer --part --description --quantity-limit [--reason] [--requested-on]` | Request a deviation |
| `deviation show CODE` | Show one deviation with quantity remaining |
| `deviation decide CODE DECISION --by [--expires-on] [--decided-on]` | Approve or reject |
| `deviation use CODE --quantity [--on]` | Consume approved deviation quantity |
| `deviation report [--as-of]` | Ageing, expiring and expired deviations; exit 1 if flagged |
| `switching state PLAN_CODE` | Sampling severity state for one plan |
| `switching record CODE PLAN_CODE OUTCOME [--recorded-on]` | Record lot outcome, apply switching rules |
| `switching report` | Severity across active plans; exit 1 if any tightened |
| `trial add --code --customer --part --quantity [--alloy] [--planned-on]` | Plan a sample trial |
| `trial show CODE` | Show one trial |
| `trial pour CODE --poured --good [--poured-on]` | Record trial pour and good count |
| `trial submit CODE` | Submit samples to the customer |
| `trial decide CODE DECISION [--findings] [--decided-on]` | Customer approval or rejection |
| `trial report` | Trials by status, yield, approved parts |
| `melt treat --code --heat --kind --agent --addition-g --treated-at --fade-minutes [--ladle]` | Record a melt treatment |
| `melt show CODE` | Show one treatment |
| `melt fade-check HEAT_CODE --pour-at` | Treatments faded at pour time; exit 1 if faded |
| `weld plan --code --lot --defect --procedure [--customer-approved] [--planned-on]` | Plan a weld repair |
| `weld show CODE` | Show one repair |
| `weld weld CODE --welder [--welded-on]` | Record welding by a named welder |
| `weld inspect CODE --method --result` | Post-weld inspection result |
| `weld report` | Repairs by status and acceptance; exit 1 if awaiting inspection |
| `ndt create --code --part --method --quantity [--lot] [--standard] [--inspector] [--examined-on] [--notes]` | Open an NDT examination |
| `ndt list [--part] [--method] [--status]` | List NDT examinations |
| `ndt show CODE` | Show an examination with indications |
| `ndt indication --code --examination --kind --disposition [--size-milli-mm] [--location]` | Record one indication on an open examination |
| `ndt complete CODE [--completed-on]` | Complete an examination; result derives from indications, exit 1 on reject |
| `ndt cancel CODE --reason` | Cancel an open examination |
| `ndt report` | Reject rate by method and worst parts; exit 1 if any rejected |
| `mechanical create --code [--tested-on] [--heat] [--part] [--alloy] [--standard] [--lab] [--notes]` | Open a mechanical test batch |
| `mechanical list [--heat] [--status]` | List mechanical test batches |
| `mechanical show CODE` | Show a batch with specimens |
| `mechanical specimen --code --batch --kind --source [--tensile-mpa] [--yield-mpa] [--elongation-bp] [--hardness-hb] [--impact-j] [--min-tensile-mpa] [--min-yield-mpa] [--min-elongation-bp]` | Record one specimen; verdict derives from minima |
| `mechanical complete CODE [--completed-on]` | Complete a batch; exit 1 on fail |
| `mechanical report` | Pass rate and tensile by alloy; exit 1 if any failed |
| `microstructure create --code [--prepared-on] [--heat] [--part] [--alloy] [--location] [--etchant] [--target-nodularity-bp] [--ferrite-min-bp] [--ferrite-max-bp] [--notes]` | Prepare a microstructure sample |
| `microstructure list [--heat] [--status]` | List microstructure samples |
| `microstructure show CODE` | Show a sample with fields |
| `microstructure field --code --sample --magnification --form --size --nodularity-bp --ferrite-bp --pearlite-bp` | Record one microscope field |
| `microstructure rate CODE [--rated-on]` | Rate a sample from field averages; exit 1 on fail |
| `microstructure report` | Pass rate and nodularity by alloy; exit 1 if any failed |
| `gating create --code --part --system --sprue-area-mm2 --runner-area-mm2 --ingate-area-mm2 --casting-g --gating-g [--revision] [--pour-time-s] [--notes]` | Draft a gating design |
| `gating list [--part] [--status]` | List gating designs |
| `gating show CODE` | Show a design with trials |
| `gating approved PART` | Show the approved design for a part; exit 1 if none |
| `gating trial --code --design --molds-poured --molds-good [--poured-on] [--heat] [--misruns]` | Record a trial pour; exit 1 on fail |
| `gating approve CODE --approved-by [--approved-on]` | Approve a design with a passed trial |
| `gating report` | Gating yield and trial report |
| `thermal create --code [--sampled-on] [--heat] [--alloy] [--cup] [--liquidus-min-c] [--liquidus-max-c] [--notes]` | Start a cooling curve sample |
| `thermal list [--heat] [--status]` | List cooling curve samples |
| `thermal show CODE` | Show a sample with points |
| `thermal point --code --sample --elapsed-s --temp-c` | Record one temperature point |
| `thermal analyse CODE` | Derive liquidus and window verdict; exit 1 outside window |
| `thermal report` | Thermal analysis report |
| `declarations create --code --part --part-weight-g [--customer] [--notes]` | Draft a material declaration |
| `declarations list [--part] [--status]` | List material declarations |
| `declarations show CODE` | Show a declaration with substances |
| `declarations substance --code --declaration --name --category --mass-g [--cas]` | Declare one substance |
| `declarations submit CODE [--submitted-on]` | Submit a declaration |
| `declarations decide CODE {accepted,rejected} [--reason] [--decided-on]` | Record the customer decision; exit 1 on rejected |
| `declarations report` | Material declaration report |
| `lifting create --code --kind --rated-kg [--description] [--interval-days] [--next-due-on] [--notes]` | Register lifting equipment |
| `lifting list [--kind] [--status] [--as-of] [--overdue-only]` | List lifting equipment |
| `lifting show CODE [--as-of]` | Show equipment with inspections |
| `lifting inspect --code --equipment --inspector --result [--inspected-on] [--defects]` | Record a thorough examination; exit 1 if quarantined |
| `lifting retire CODE --reason` | Retire equipment permanently |
| `lifting report --as-of` | Lifting register report; exit 1 if overdue or quarantined |
| `vibration create --code --machine --zone-b-milli --zone-c-milli --zone-d-milli [--surveyed-on] [--notes]` | Open a vibration survey |
| `vibration list [--machine] [--status]` | List vibration surveys |
| `vibration show CODE` | Show a survey with readings |
| `vibration reading --code --survey --point --axis --velocity-milli` | Record one velocity reading |
| `vibration close CODE` | Close a survey on its worst zone; exit 1 on zone C/D |
| `vibration trend MACHINE` | Closed survey trend for a machine; exit 1 if worsened |
| `vibration report` | Vibration survey report |
| `oil create --code --machine --viscosity-milli --viscosity-min-milli --viscosity-max-milli --max-water-ppm --metal-limit-ppm [--sampled-on] [--water-ppm] [--notes]` | Open an oil sample |
| `oil list [--machine] [--status]` | List oil samples |
| `oil show CODE` | Show a sample with metals |
| `oil metal --code --sample --metal --ppm` | Record one wear-metal reading |
| `oil report-sample CODE` | Derive the sample verdict; exit 1 unless normal |
| `oil report` | Oil analysis report |
| `kaizen submit --code --title --category --proposer [--area] [--annual-saving-cents] [--submitted-on] [--notes]` | Submit an improvement suggestion |
| `kaizen list [--category] [--status]` | List suggestions |
| `kaizen show CODE` | Show a suggestion with actions |
| `kaizen decide CODE {approved,rejected} [--reason] [--decided-on]` | Approve or reject; exit 1 on rejected |
| `kaizen action --code --suggestion --description --owner [--due-on]` | Add an implementation action |
| `kaizen complete CODE [--done-on]` | Complete an implementation action |
| `kaizen report` | Kaizen participation and savings report |
| `five-s create --code --area --auditor [--audited-on] [--target-bp] [--notes]` | Open a 5S audit |
| `five-s list [--area] [--status]` | List 5S audits |
| `five-s show CODE` | Show an audit with pillar scores |
| `five-s score --code --audit --pillar --score [--findings]` | Score one pillar 0..5 |
| `five-s close CODE` | Close an audit; exit 1 below target |
| `five-s report` | 5S audit report |
| `silica create --code --area --task --worker [--sampled-on] [--shift-minutes] [--limit-ug-m3] [--notes]` | Open a silica exposure sample |
| `silica list [--area] [--task] [--status]` | List silica samples |
| `silica show CODE` | Show a sample with its readings |
| `silica reading --code --sample --period-minutes --concentration-ug-m3 [--location]` | Record a timed concentration reading |
| `silica report-sample CODE` | Report a sample; exit 1 over the limit |
| `silica report` | Silica exposure report by area |
| `noise create --code --area --task --worker [--surveyed-on] [--shift-minutes] [--criterion-db] [--exchange-db] [--notes]` | Open a noise dosimetry survey |
| `noise list [--area] [--task] [--status]` | List noise surveys |
| `noise show CODE` | Show a survey with its readings |
| `noise reading --code --survey --period-minutes --level-db [--location]` | Record a timed sound-level reading |
| `noise report-survey CODE` | Report a survey; exit 1 over dose |
| `noise report` | Noise dose report by area |
| `heat-stress create --code --area --category --worker [--surveyed-on] [--shift-minutes] [--unacclimatised] [--limit-wbgt-milli] [--notes]` | Open a heat-stress WBGT survey |
| `heat-stress list [--area] [--category] [--status]` | List heat-stress surveys |
| `heat-stress show CODE` | Show a survey with its readings |
| `heat-stress reading --code --survey --period-minutes --wbgt-milli [--location]` | Record a timed WBGT reading |
| `heat-stress report-survey CODE` | Report a survey; exit 1 over the limit |
| `heat-stress report` | Heat-stress report by area |
| `respirator create --code --worker --mask-model [--kind] [--method] [--area] [--mask-size] [--tested-on] [--notes]` | Open a respirator fit test |
| `respirator list [--worker] [--kind] [--status]` | List respirator fit tests |
| `respirator show CODE` | Show a fit test with its exercises |
| `respirator exercise --code --test --exercise [--fit-factor] [--result]` | Record one protocol exercise |
| `respirator report-test CODE` | Report a fit test; exit 1 on fail |
| `respirator report [--as-of]` | Fit-test report with overdue retests |
| `loto create --code --equipment [--area] [--revision] [--notes]` | Open a draft lockout procedure |
| `loto list [--area] [--status]` | List lockout procedures |
| `loto show CODE` | Show a procedure with energy sources and audits |
| `loto source --code --procedure --energy-kind --isolation-point [--lock-device] [--verification]` | Add an energy source to a draft procedure |
| `loto complete-source CODE --lock-device --verification` | Fill in a source lock device and verification |
| `loto activate CODE` | Activate a complete draft procedure |
| `loto audit --code --procedure --auditor --result [--audited-on] [--findings]` | Record a periodic audit; exit 1 on fail |
| `loto retire CODE` | Retire a procedure |
| `loto report [--as-of]` | Lockout report with overdue reviews |
| `hot-work issue --code --area --work-kind [--valid-minutes] [--location] [--fire-watch] [--valid-on] [--notes]` | Issue a hot-work permit |
| `hot-work list [--area] [--status]` | List hot-work permits |
| `hot-work show CODE` | Show a permit with its checks |
| `hot-work check --code --permit --check-kind --result --checked-by` | Record one required check |
| `hot-work start CODE --started-at` | Start work once checks pass |
| `hot-work close CODE --work-ended-at --watch-ended-at` | Close a permit after the fire watch |
| `hot-work report [--as-of]` | Hot-work report with stale permits |
| `dust create --code --unit --differential-pressure-pa [--area] [--inlet-temp-c] [--inspected-on] [--notes]` | Open a dust-collector inspection |
| `dust list [--unit] [--status]` | List dust-collector inspections |
| `dust show CODE` | Show an inspection with its findings |
| `dust finding --code --inspection --component --condition [--note]` | Record one component finding |
| `dust report-inspection CODE` | Report an inspection; exit 1 if action required |
| `dust report [--as-of]` | Dust report with overdue units |
| `forklift create --code --truck --operator [--shift] [--hour-meter] [--inspected-on] [--notes]` | Open a forklift pre-shift inspection |
| `forklift list [--truck] [--status]` | List forklift inspections |
| `forklift show CODE` | Show an inspection with its findings |
| `forklift finding --code --inspection --component --condition [--note]` | Record one checklist finding |
| `forklift report-inspection CODE` | Report an inspection; exit 1 unless fit |
| `forklift report [--as-of]` | Forklift fleet report |
| `sequence plan-create --code --furnace [--planned-on] [--start-minute] [--notes]` | Open a heat sequence plan |
| `sequence plan-list [--furnace] [--status]` | List sequence plans |
| `sequence plan-show CODE` | Show a plan with timed steps |
| `sequence step-add --code --plan --heat --family --charge-kg --melt-minutes --due-minute` | Append a heat to a plan |
| `sequence rule-set --code --from-family --to-family --minutes [--flush-kg]` | State a changeover rule |
| `sequence optimise CODE` | Reorder a plan to its lowest score |
| `sequence release CODE` | Release an optimised plan; exit 1 if late |
| `sequence report` | Sequence report by furnace |
| `charge plan-create --code --alloy --element --total-kg --min-bp --max-bp [--notes]` | Open a charge optimisation plan |
| `charge candidate-add --code --plan --material --cost-cents-per-kg --element-bp --available-kg [--carbon-milli-kg-per-kg]` | Offer a candidate material to a plan |
| `charge plan-list [--alloy] [--status]` | List charge plans |
| `charge plan-show CODE` | Show a plan with candidates and blend |
| `charge optimise CODE` | Record the cheapest feasible blend |
| `charge release CODE` | Release an optimised plan to the melt shop |
| `charge cancel CODE` | Cancel a draft or optimised plan |
| `charge report` | Charge report by alloy |
| `cooling system-create --code --name --kind --volume-litres [--serves] [--flow-litres-min] [--ph-min-milli] [--ph-max-milli] [--conductivity-max-us] [--hardness-max-mg-l] [--cycles-max-milli] [--test-interval-days] [--notes]` | Register a cooling water system with chemistry limits |
| `cooling system-list [--kind] [--status]` | List cooling systems |
| `cooling system-show CODE` | Show a system with tests and treatments |
| `cooling system-status CODE --status` | Move a system to a new status |
| `cooling test-record --code --system --ph-milli --conductivity-us --makeup-conductivity-us --hardness-mg-l [--tested-on] [--chlorine-milli-mg-l]` | Record a chemistry test; cycles and verdict derived, exit 1 on action |
| `cooling treatment-record --code --system --kind [--treated-on] [--quantity-milli] [--unit] [--cost-cents] [--notes]` | Record a treatment dose or blowdown |
| `cooling report [--as-of]` | Cooling report: overdue tests and treatment spend |
| `air compressor-create --code --name --kind --rated-kw-milli --rated-flow-litres-min --header-pressure-deci-kpa --specific-power-milli [--energy-cents-per-kwh] [--notes]` | Register a compressor with its rated duty |
| `air compressor-list [--kind] [--status]` | List compressors |
| `air compressor-show CODE` | Show a compressor with readings and leaks |
| `air compressor-status CODE --status` | Move a compressor to a new status |
| `air reading-record --code --compressor --pressure-deci-kpa --dew-point-milli-c [--read-on] [--flow-litres-min] [--energy-kwh-milli]` | Record a header pressure and dew-point reading |
| `air leak-record --code --location --orifice-milli-mm --pressure-deci-kpa [--compressor] [--found-on] [--notes]` | Register a leak; flow and severity derived, exit 1 if major or critical |
| `air leak-list [--status] [--severity]` | List leaks by estimated flow |
| `air leak-show CODE` | Show one leak |
| `air leak-repair CODE [--repaired-on] [--repair-cost-cents]` | Close a leak as repaired |
| `air report [--year-hours]` | Priced open-leak report |
| `burner create --code --name --kind --rated-kw-milli [--furnace] [--oxygen-min-bp] [--oxygen-max-bp] [--co-max-ppm] [--safety-test-interval-days] [--notes]` | Register a burner with its combustion window |
| `burner list [--kind] [--status]` | List burners |
| `burner show CODE` | Show a burner with readings and safety tests |
| `burner status CODE --status` | Move a burner to a new status; failed safeguards block firing |
| `burner flue-record --code --burner --oxygen-bp [--co-ppm] [--flue-temp-c] [--read-on]` | Record a flue-gas reading; verdict derived, exit 1 if unsafe or inefficient |
| `burner safety-test --code --burner --kind --result [--tested-on] [--notes]` | Record a flame-safeguard safety test; exit 1 on fail |
| `burner report [--as-of]` | Burner report: flagged flue and overdue safeguards |
| `quench tank-create --code --name --medium --volume-litres [--temp-min-c] [--temp-max-c] [--concentration-min-bp] [--concentration-max-bp] [--agitation-min-litres-min] [--test-interval-days] [--notes]` | Register a quench tank with bath limits |
| `quench tank-list [--medium] [--status]` | List quench tanks |
| `quench tank-show CODE` | Show a tank with tests and loads |
| `quench tank-status CODE --status` | Move a tank to a new status |
| `quench test-record --code --tank --temp-c [--concentration-bp] [--agitation-litres-min] [--tested-on]` | Record a bath test; verdict derived, exit 1 on action |
| `quench load-record --code --tank --part --mass-kg --entry-temp-c [--loaded-on] [--bath-temp-after-c] [--notes]` | Record a quench load; exit 1 if overloaded |
| `quench report [--as-of]` | Quench report: action verdicts and overdue tests |
| `blast machine-create --code --name --kind --media-kind --media-size-milli-mm [--wheel-kw-milli] [--profile-min-milli-mm] [--profile-max-milli-mm] [--notes]` | Register a blast machine with media and profile window |
| `blast machine-list [--kind] [--status]` | List blast machines |
| `blast machine-show CODE` | Show a machine with runs and top-ups |
| `blast machine-status CODE --status` | Move a machine to a new status |
| `blast run-record --code --machine --part --quantity --minutes --grade [--profile-milli-mm] [--run-on]` | Record a blast run; exit 1 if profile fails |
| `blast topup-record --code --machine --kg [--topped-on] [--cost-cents] [--notes]` | Record a media top-up |
| `blast report` | Blast report: failed runs and media consumption |
| `coil create --code --furnace --turns --rated-kw-milli [--insulation-min-megaohm-milli] [--outlet-temp-max-c] [--test-interval-days] [--notes]` | Register an induction coil with health limits |
| `coil list [--furnace] [--status]` | List induction coils |
| `coil show CODE` | Show a coil with tests and repairs |
| `coil status CODE --status` | Move a coil to a new status |
| `coil test-record --code --coil --insulation-megaohm-milli [--outlet-temp-c] [--inlet-temp-c] [--tested-on]` | Record an insulation and cooling test; exit 1 on action |
| `coil repair-record --code --coil --description [--repaired-on] [--cost-cents] [--downtime-minutes]` | Record a coil repair |
| `coil report [--as-of]` | Coil health report |
| `coating line-create --code --name --kind --film-min-micron --film-max-micron [--cure-min-c] [--cure-max-c] [--notes]` | Register a coating line |
| `coating line-list [--kind] [--status]` | List coating lines |
| `coating line-show CODE` | Show a line with runs and materials |
| `coating line-status CODE --status` | Move a line to a new status |
| `coating run-record --code --line --part --quantity --film-micron [--cure-temp-c] [--run-on]` | Record a coating run; exit 1 on action |
| `coating material-record --code --line --kg [--used-on] [--cost-cents] [--notes]` | Record coating material used |
| `coating report` | Coating report |
| `reclaim create --code --name --kind --capacity-kg-per-hour [--recovery-min-bp] [--loi-max-bp] [--notes]` | Register a sand reclaimer |
| `reclaim list [--kind] [--status]` | List sand reclaimers |
| `reclaim show CODE` | Show a reclaimer with batches and energy |
| `reclaim status CODE --status` | Move a reclaimer to a new status |
| `reclaim batch-record --code --reclaimer --input-kg --output-kg [--loi-bp] [--run-on]` | Record a reclamation batch; exit 1 on action |
| `reclaim energy-record --code --reclaimer --kwh-milli [--used-on] [--cost-cents] [--notes]` | Record reclaimer energy use |
| `reclaim report` | Sand reclamation report |
| `core-store create --code --name [--humidity-max-bp] [--shelf-life-days] [--notes]` | Register a core store |
| `core-store list [--status] [--as-of]` | List core stores |
| `core-store show CODE [--as-of]` | Show a store with batches and readings |
| `core-store status CODE --status` | Open, close or retire a store |
| `core-store batch-store --code --store --part --quantity [--stored-on]` | Store a batch of made cores |
| `core-store batch-status CODE --status` | Issue, bake or scrap a core batch |
| `core-store reading-record --code --store --humidity-bp [--temperature-c] [--read-on]` | Record a humidity reading; exit 1 on action |
| `core-store report [--as-of]` | Core storage report |
| `fettling cell-create --code --name --wheel-kind --wheel-diameter-min-mm [--extraction-min-milli-ms] [--notes]` | Register a fettling cell |
| `fettling cell-list [--wheel-kind] [--status]` | List fettling cells |
| `fettling cell-show CODE` | Show a cell with checks and shifts |
| `fettling cell-status CODE --status` | Move a cell to a new status |
| `fettling check-record --code --cell --wheel-diameter-mm [--extraction-milli-ms] [--checked-on]` | Record a wheel check; exit 1 on fail |
| `fettling shift-record --code --cell --part --quantity --minutes [--worked-on]` | Record fettling shift output |
| `fettling report` | Fettling report |
| `shakeout line-create --code --name --temp-max-c [--cooling-min-minutes] [--notes]` | Register a shakeout line |
| `shakeout line-list [--status]` | List shakeout lines |
| `shakeout line-show CODE` | Show a line with runs and sand returns |
| `shakeout line-status CODE --status` | Move a line to a new status |
| `shakeout run-record --code --line --part --quantity --temp-c [--cooling-minutes] [--run-on]` | Record a shakeout run; exit 1 on action |
| `shakeout sand-return --code --line --kg [--returned-on] [--notes]` | Record moulding sand returned |
| `shakeout report` | Shakeout report |
| `dispatch bay-create --code --name --weight-limit-kg [--notes]` | Register a dispatch loading bay |
| `dispatch bay-list [--status]` | List dispatch bays |
| `dispatch bay-show CODE` | Show a bay with loadings and checks |
| `dispatch bay-status CODE --status` | Open, close, maintain or retire a bay |
| `dispatch loading-record --code --bay --vehicle --weight-kg --restraint [--quantity] [--loaded-on]` | Record a vehicle loading; exit 1 on action |
| `dispatch check-record --code --bay --result [--checked-on] [--notes]` | Record a bay safety check; exit 1 on fail |
| `dispatch report` | Dispatch yard report |
| `pattern-shop rack-create --code --name --capacity [--notes]` | Register a pattern storage rack |
| `pattern-shop rack-list [--status] [--as-of]` | List pattern racks |
| `pattern-shop rack-show CODE [--as-of]` | Show a rack with inspections, repairs and loans |
| `pattern-shop rack-status CODE --status` | Open, close or retire a rack |
| `pattern-shop inspect-record --code --rack --pattern --condition [--inspected-on] [--notes]` | Record a pattern inspection; exit 1 if repair needed |
| `pattern-shop repair-open --code --rack --pattern [--opened-on] [--cost-cents] [--notes]` | Open a pattern repair |
| `pattern-shop repair-status CODE --status [--cost-cents]` | Move a pattern repair to a new status |
| `pattern-shop loan-record --code --rack --pattern --borrower --due-on [--loaned-on]` | Loan a pattern to moulding |
| `pattern-shop loan-return CODE [--returned-on]` | Return a loaned pattern |
| `pattern-shop report [--as-of]` | Pattern shop report |
| `simulation run-create --code --part --alloy --pouring-temp-c --mould-temp-c --predicted-shrinkage-bp --predicted-porosity-bp [--software] [--mesh-elements] [--run-on] [--notes]` | Record a simulation run with predicted defect rates |
| `simulation run-list [--part] [--status]` | List simulation runs |
| `simulation run-show CODE` | Show one run with findings and actuals |
| `simulation finding-add --code --run --kind --severity-bp [--location] [--notes]` | Flag a predicted defect location; exit 1 if severe |
| `simulation finding-disposition CODE --disposition` | Accept or mitigate one finding |
| `simulation run-decide CODE --decision` | Complete, approve or reject a run; approval needs no open findings |
| `simulation actual-record --code --run --quantity --actual-porosity-bp [--lot] [--scrap-quantity] [--compared-on]` | Compare poured castings with the prediction; exit 1 if inaccurate |
| `simulation report` | Model accuracy by alloy and approval backlog |
| `lev hood-create --code --name --kind --design-velocity-milli-ms [--area] [--duct-diameter-mm] [--notes]` | Register an extraction hood with its design velocity |
| `lev hood-list [--area] [--status]` | List extraction hoods |
| `lev hood-show CODE` | Show one hood with readings and filter changes |
| `lev hood-status CODE --status` | Move a hood to a new status |
| `lev reading-record --code --hood --face-velocity-milli-ms [--duct-pressure-pa] [--read-on] [--notes]` | Measure capture velocity against design; exit 1 on fail |
| `lev filter-record --code --hood --kind [--pressure-drop-pa] [--cost-cents] [--changed-on] [--notes]` | Record a filter change with its cost |
| `lev report [--as-of]` | Capture health: failing hoods and stale readings |
| `lubrication point-create --code --name --lubricant --kind --interval-days [--asset] [--dose-ml] [--notes]` | Register a lubrication point with interval and dose |
| `lubrication point-list [--asset] [--status]` | List lubrication points |
| `lubrication point-show CODE` | Show one point with its visit history |
| `lubrication point-status CODE --status` | Move a point to a new status |
| `lubrication complete --code --point [--quantity-ml] [--condition] [--done-on] [--notes]` | Record one lubrication visit; exit 1 on dry or contaminated |
| `lubrication report [--as-of]` | Overdue points, abnormal findings, consumption |
| `bulk-gas tank-create --code --name --gas --capacity-litres [--reorder-litres] [--notes]` | Register a bulk gas tank |
| `bulk-gas tank-list [--gas] [--status]` | List bulk gas tanks with levels |
| `bulk-gas tank-show CODE` | Show one tank with its event history |
| `bulk-gas tank-status CODE --status` | Move a tank to a new status |
| `bulk-gas event-record --code --tank --kind --litres [--cost-cents] [--event-on] [--notes]` | Record a delivery, consumption or adjustment; exit 1 below reorder |
| `bulk-gas report` | Levels by gas and tanks below reorder point |
| `degassing unit-create --code --name --kind --hydrogen-limit-milli [--rotor-rpm] [--notes]` | Register a degassing unit with its hydrogen limit |
| `degassing unit-list [--kind] [--status]` | List degassing units |
| `degassing unit-show CODE` | Show one unit with its treatments |
| `degassing unit-status CODE --status` | Move a unit to a new status |
| `degassing treatment-record --code --degasser --minutes --hydrogen-before-milli --hydrogen-after-milli [--heat] [--alloy] [--treated-on] [--notes]` | Record a treatment; exit 1 when the melt is not ready |
| `degassing report` | Readiness by unit and alloy |
| `shell-room build-create --code --part --target-layers [--pattern] [--started-on] [--notes]` | Start a shell build with its target layer count |
| `shell-room build-list [--part] [--status]` | List shell builds |
| `shell-room build-show CODE` | Show one build with its layers |
| `shell-room build-status CODE --status` | Move a build; ready needs the target layers |
| `shell-room layer-add --code --build --kind [--slurry] [--stucco] [--dried-minutes] [--applied-on] [--notes]` | Apply one coat in sequence |
| `shell-room report` | Shell yield and builds short of target |
| `surcharge index-create --code --name --metal --base-cents-per-kg [--notes]` | Register a surcharge index with its base price |
| `surcharge index-list [--metal] [--status]` | List surcharge indexes with movement |
| `surcharge index-show CODE` | Show one index with its period points |
| `surcharge index-status CODE --status` | Move an index to a new status |
| `surcharge point-record --code --index --period --value-cents-per-kg [--notes]` | Record one period value, once per period |
| `surcharge quote CODE --weight-kg [--pass-through-falls]` | Surcharge for one weight at the latest period |
| `surcharge report` | Movement by index; exit 1 when an index has no points |
| `consignment account-create --code --customer --part [--site] [--unit-price-cents] [--min-quantity] [--notes]` | Open a consignment account for a part at a customer site |
| `consignment account-list [--customer] [--status]` | List consignment accounts with book stock |
| `consignment account-show CODE` | Show one account with its events |
| `consignment account-status CODE --status` | Move an account to a new status |
| `consignment event-record --code --account --kind --quantity [--event-on] [--reference] [--notes]` | Record a delivery, withdrawal, return or count; exit 1 below minimum |
| `consignment report` | Stock value, below-minimum accounts and count variances |
| `freight carrier-create --code --name [--kind] [--payment-terms-days] [--insurance-limit-cents] [--notes]` | Register a carrier the foundry books freight with |
| `freight carrier-list [--kind] [--status]` | List carriers with booking totals |
| `freight carrier-show CODE` | Show one carrier with its bookings |
| `freight carrier-status CODE --status` | Move a carrier to a new status |
| `freight booking-create --code --carrier --origin --destination --weight-kg --quoted-cents [--booked-on] [--promised-on] [--notes]` | Book one lane movement at the quoted price |
| `freight booking-list [--carrier] [--status]` | List freight bookings |
| `freight booking-show CODE` | Show one booking with its claims |
| `freight booking-status CODE --status` | Move a booking to a new status |
| `freight delivery-record CODE --invoiced-cents [--delivered-on]` | Record arrival and invoice; exit 1 over quote or late |
| `freight claim-open --code --booking --kind --claimed-cents [--opened-on] [--notes]` | Open a damage, loss, delay or shortage claim |
| `freight claim-settle CODE --status [--recovered-cents] [--settled-on]` | Settle or reject a claim with its recovery |
| `freight report` | Freight spend, over-invoicing, lateness and open claims |
| `core-shooter machine-create --code --name [--kind] [--amine-limit-milli-ppm] [--notes]` | Register a core shooter with its scrubber amine limit |
| `core-shooter machine-list [--kind] [--status]` | List core shooters with yield and scrubber verdict |
| `core-shooter machine-show CODE` | Show one shooter with shots and readings |
| `core-shooter machine-status CODE --status` | Move a shooter to a new status |
| `core-shooter shot-record --code --shooter --core-box --sand-kg --good-cores [--part] [--amine-ml] [--cure-seconds] [--scrap-cores] [--shot-on] [--notes]` | Record one production shot with good and scrap cores |
| `core-shooter reading-record --code --shooter --amine-milli-ppm [--read-on] [--notes]` | Record a scrubber reading; exit 1 on fail |
| `core-shooter report` | Yield, amine use and scrubber health by machine |
| `surveillance programme-create --code --name --kind [--interval-days] [--notes]` | Start a surveillance programme on a test interval |
| `surveillance programme-list [--kind] [--status]` | List surveillance programmes with enrolment counts |
| `surveillance programme-show CODE` | Show one programme with its enrolments |
| `surveillance programme-status CODE --status` | Move a programme to a new status |
| `surveillance enrol --code --programme --employee [--enrolled-on] [--notes]` | Enrol one employee code on a programme |
| `surveillance test-record --code --enrolment --result [--tested-on] [--notes]` | Record a test result; exit 1 on refer |
| `surveillance referral-close CODE [--status] [--closed-on]` | Book or close one referral |
| `surveillance report [--as-of]` | Overdue tests and open referrals |
| `tool-crib item-create --code --name [--kind] [--location] [--replacement-cents] [--notes]` | Register a crib item at its home location |
| `tool-crib item-list [--kind] [--status]` | List crib items with open issues |
| `tool-crib item-show CODE` | Show one item with its issue history |
| `tool-crib item-status CODE --status` | Move an item to a new status |
| `tool-crib issue --code --item --to [--job] [--issued-on] [--due-on] [--notes]` | Issue one available item to a person or job |
| `tool-crib return CODE [--condition] [--returned-on]` | Return an issued item; exit 1 on damaged or lost |
| `tool-crib report [--as-of]` | Issued, overdue, repair and lost items |
| `wax-room injector-create --code --name [--temp-min-c] [--temp-max-c] [--notes]` | Register a wax injector with its temperature window |
| `wax-room injector-list [--status]` | List injectors with pattern yield |
| `wax-room injector-show CODE` | Show one injector with its injections |
| `wax-room injector-status CODE --status` | Move an injector to a new status |
| `wax-room batch-create --code --kg [--kind] [--ash-bp] [--received-on] [--notes]` | Receive one wax batch with its ash content |
| `wax-room batch-list [--kind] [--status]` | List wax batches |
| `wax-room batch-status CODE --status` | Move a wax batch to a new status |
| `wax-room injection-record --code --injector --batch --temp-c --good-patterns [--part] [--scrap-patterns] [--wax-kg] [--injected-on] [--notes]` | Record one injection run inside the temperature window |
| `wax-room report [--ash-limit-bp]` | Pattern yield, wax stock and high-ash batches |
| `die-casting cell-create --code --name [--clamp-tonnes] [--notes]` | Register a die-casting cell by clamp force |
| `die-casting cell-list [--status]` | List cells with run yield |
| `die-casting cell-show CODE` | Show one cell with its runs |
| `die-casting cell-status CODE --status` | Move a cell to a new status |
| `die-casting die-create --code [--part] [--cavities] [--service-interval-shots] [--notes]` | Register a casting die with its service interval |
| `die-casting die-list [--status]` | List dies with shots to service |
| `die-casting die-show CODE` | Show one die with its runs |
| `die-casting die-status CODE --status` | Move a die to a new status |
| `die-casting die-service CODE` | Reset the shot counter after die service |
| `die-casting run-record --code --cell --die --shots --good-castings [--alloy] [--scrap-castings] [--cycle-seconds] [--die-temp-c] [--run-on] [--notes]` | Record one production run; shots advance the die counter |
| `die-casting report` | Cell yield and dies due for service |
| `grinding wheel-create --code --kind --diameter-mm [--discard-mm] [--max-rpm] [--notes]` | Register a grinding wheel at its new diameter |
| `grinding wheel-list [--status]` | List wheels with wear left |
| `grinding wheel-show CODE` | Show one wheel with its events |
| `grinding wheel-status CODE --status` | Move a wheel to a new status |
| `grinding ring-test --code --wheel --verdict [--event-on]` | Record a ring test; failure quarantines the wheel |
| `grinding mount --code --wheel --machine [--event-on]` | Mount a ring-tested wheel above its discard diameter |
| `grinding dress --code --wheel --diameter-mm [--event-on]` | Dress or measure the wheel down to a new diameter |
| `grinding report` | Untested, quarantined and near-discard wheels |
| `returnables type-create --code --kind [--deposit-cents] [--owned] [--notes]` | Register a returnable packaging type and its fleet |
| `returnables type-list [--kind]` | List returnable types with units out |
| `returnables type-show CODE` | Show one type with its movements |
| `returnables move --code --type --movement --quantity [--customer] [--moved-on] [--notes]` | Move units out, back, lost or scrapped within the fleet |
| `returnables report` | Fleet position and deposit owed |
| `passes issue --code --kind --person --expires-on [--company] [--host] [--induction-on] [--notes]` | Issue a site pass with an expiry date |
| `passes list [--status] [--as-of]` | List passes with expiry state |
| `passes show CODE` | Show one pass with its gate events |
| `passes status CODE --status` | Move a pass to a new status |
| `passes sign-in --code --pass-code [--event-on]` | Sign a pass holder in; expired or uninducted refused |
| `passes sign-out --code --pass-code [--event-on]` | Sign a pass holder out at the gate |
| `passes report [--as-of]` | Who is on site, overstays and uninducted contractors |
| `climate zone-create --code --name [--humidity-min-bp] [--humidity-max-bp] [--temp-min-c] [--temp-max-c] [--reading-interval-days] [--notes]` | Register a climate-controlled storage zone |
| `climate zone-list` | List zones with latest verdict |
| `climate zone-show CODE` | Show one zone with its readings |
| `climate reading-record --code --zone --humidity-bp --temp-c [--read-on] [--notes]` | Record a humidity and temperature reading |
| `climate report [--as-of]` | Excursions, watch zones and overdue readings |
| `bricks receive --code --kind --quantity [--shape] [--reorder-level] [--received-on] [--notes]` | Receive a batch of refractory bricks into store |
| `bricks list [--kind]` | List batches with stock |
| `bricks show CODE` | Show one batch with its issues |
| `bricks dry CODE [--dried-on]` | Record drying so the batch may be issued |
| `bricks issue --code --batch --quantity [--job] [--issued-on] [--notes]` | Issue dried bricks to a lining job within stock |
| `bricks report` | Stock by kind, undried batches and reorder alerts |
| `booths booth-create --code --name [--design-velocity-milli] [--max-pressure-pa] [--notes]` | Register a paint booth with its design airflow |
| `booths booth-list [--status]` | List booths with latest verdict |
| `booths booth-show CODE` | Show one booth with readings and filter changes |
| `booths booth-status CODE --status` | Move a booth to a new status |
| `booths reading-record --code --booth --velocity-milli --pressure-pa [--read-on] [--notes]` | Record a face-velocity and pressure reading |
| `booths filter-change --code --booth [--filter-kind] [--cost-cents] [--changed-on] [--notes]` | Record a filter change with its cost |
| `booths report` | Failing and watch booths, unmeasured booths, filter cost |
| `pipeline run-list [--status]` | List recorded bundle import runs |
| `pipeline run-show CODE` | Show one import run by its code |
| `pipeline report` | Import run counts, rows landed, retryable partial runs |
| `extinguishers unit-create --code --location --kind --nominal-weight-g [--manufactured-on] [--notes]` | Register a fire extinguisher |
| `extinguishers unit-list [--status]` | List extinguishers with verdict and due dates |
| `extinguishers unit-show CODE` | Show one extinguisher with checks and services |
| `extinguishers unit-status CODE --status` | Move an extinguisher to a new status |
| `extinguishers check-record --code --extinguisher --weight-g [--pressure-failed] [--pin-broken] [--checked-on] [--notes]` | Record a monthly visual check |
| `extinguishers service-record --code --extinguisher --service-kind [--cost-cents] [--serviced-on] [--notes]` | Record service, pressure test, refill or repair |
| `extinguishers report` | Overdue checks and services, failed units, coverage |
| `steam-traps trap-create --code --location --kind --orifice-mm --pressure-kpa [--notes]` | Register a steam trap |
| `steam-traps trap-list [--status]` | List traps with condition and priced loss |
| `steam-traps trap-show CODE` | Show one trap with surveys and repairs |
| `steam-traps trap-status CODE --status` | Move a trap to a new status |
| `steam-traps survey-record --code --trap --condition [--surveyed-on] [--notes]` | Survey a trap and price its loss |
| `steam-traps repair-record --code --trap [--cost-cents] [--repaired-on] [--notes]` | Repair a trap, report payback |
| `steam-traps report` | Failure census, priced losses, stale surveys |
| `pressure-vessels vessel-create --code --location --kind --design-pressure-kpa --nominal-thickness-milli-mm --minimum-thickness-milli-mm [--commissioned-on] [--notes]` | Register a pressure vessel |
| `pressure-vessels vessel-list [--status]` | List vessels with rate and remaining life |
| `pressure-vessels vessel-show CODE` | Show one vessel with readings and examinations |
| `pressure-vessels vessel-status CODE --status` | Move a vessel to a new status |
| `pressure-vessels reading-record --code --vessel --thickness-milli-mm [--point] [--measured-on] [--notes]` | Record a thickness reading |
| `pressure-vessels examination-record --code --vessel --examination-kind --result [--cost-cents] [--examined-on] [--notes]` | Record a statutory examination |
| `pressure-vessels report` | Condemned vessels, short life, overdue examinations |
| `demand report [--alpha-bp]` | Intake series, forecast backtest, seasonality, XYZ census |
| `demand series [--part]` | Monthly ordered quantity, zero-filled |
| `demand parts` | Part pattern classes with next-month forecasts |
| `reliability report` | Asset profiles, repeat offenders, wear-out assets |
| `reliability assets` | One reliability profile per asset with breakdowns |
| `reliability pareto` | Downtime minutes by category with cumulative share |
| `load report [--demand-cents-per-kw]` | Metered assets, coincident peak, demand charge |
| `load assets` | One load profile per metered asset, peak first |
| `lead-time report [--daily-demand-g]` | Lead-time census, late orders named |
| `lead-time suppliers [--daily-demand-g]` | Supplier lead-time profiles, slowest first |
| `thermography survey-create --code --asset --asset-kind --ambient-tenth-c [--surveyed-on] [--notes]` | Open a thermography survey |
| `thermography survey-list` | List surveys with open hotspot counts |
| `thermography survey-show CODE` | Show one survey with its hotspots |
| `thermography hotspot-record --code --survey --point --temperature-tenth-c --reference-tenth-c [--load-bp] [--notes]` | Record a graded hotspot |
| `thermography hotspot-resolve CODE [--resolved-on]` | Mark a hotspot repaired |
| `thermography report` | Open hotspots by severity, worst rises |
| `blades create --code --kind --diameter-mm --rated-cuts [--teeth] [--cost-cents] [--notes]` | Register a saw blade |
| `blades list [--status]` | List blades, optionally by status |
| `blades show CODE` | Show one blade with cuts and events |
| `blades status CODE STATUS` | Move a blade between statuses |
| `blades cuts-record --code --blade --part --cuts [--material] [--cut-on] [--notes]` | Log cuts against a blade |
| `blades event-record --code --blade --event [--cost-cents] [--event-on] [--notes]` | Record sharpening, repair or inspection |
| `blades report` | Fleet census, cost per cut, life flags |
| `drift instruments` | Drift profile per instrument, worst tolerance use first |
| `drift report` | Out-of-tolerance visits and interval recommendations |
| `transit carriers` | Transit profile per carrier |
| `transit customers` | Transit profile per customer |
| `transit report [--as-of]` | Transit volumes, percentiles and overdue loads |
| `win-loss customers` | Win/loss profile per customer |
| `win-loss report` | Win rates by lead-time and value band |
| `flasks create --code --material --length-mm --width-mm --depth-mm --rated-uses [--cost-cents] [--notes]` | Register a moulding flask |
| `flasks list [--status]` | List flasks, optionally by status |
| `flasks show CODE` | Show one flask with uses and events |
| `flasks status CODE STATUS` | Move a flask between statuses |
| `flasks uses-record --code --flask --mould --uses [--used-on] [--notes]` | Log moulding cycles |
| `flasks event-record --code --flask --event [--cost-cents] [--event-on] [--notes]` | Record inspection or repair |
| `flasks report` | Fleet census, cost per use, inspection flags |
| `backlog assets [--as-of]` | Open backlog per asset |
| `backlog report [--as-of]` | Open and overdue work, ageing bands, throughput |
| `spend suppliers` | Spend profile per supplier |
| `spend kinds` | Ordered spend per material kind |
| `spend report` | Spend totals, concentration and unfilled orders |
| `skills profiles [--as-of]` | Coverage profile per skill |
| `skills report [--as-of]` | Gaps, single points and expiring certifications |
| `filters create --code --material --pore-ppi --size-mm [--batch] [--cost-cents] [--notes]` | Register a ceramic filter |
| `filters list [--status]` | List filters, optionally by status |
| `filters show CODE` | Show one filter with its pour |
| `filters status CODE STATUS` | Move a filter between statuses |
| `filters use-record --code --filter --heat --metal-kg --verdict [--used-on] [--notes]` | Record a single pour |
| `filters report` | Stock census, verdict mix, problem batches |
| `ppe create --code --kind --replacement-days [--size] [--cost-cents] [--notes]` | Register a PPE item |
| `ppe list [--status]` | List PPE items, optionally by status |
| `ppe show CODE` | Show one item with its issues |
| `ppe issue --code --item --employee [--issued-on] [--notes]` | Issue kit to a person |
| `ppe return CODE [--condition] [--returned-on]` | Return issued kit |
| `ppe report` | Stock census, gaps, replacement-due kit |
| `complaint-response customers [--as-of]` | Complaint profile per customer |
| `complaint-response report [--as-of]` | Open and overdue complaints, closure speed |
| `return-analytics reasons` | Return volume by reason code |
| `return-analytics report [--as-of]` | Short receipts and pending dispositions |
| `slings create --code --kind --rated-kg [--legs] [--exam-interval-days] [--cost-cents] [--notes]` | Register a lifting sling |
| `slings list [--status]` | List slings, optionally by status |
| `slings show CODE` | Show one sling with examinations |
| `slings plan CODE --load-kg [--angle-degrees]` | Judge a planned lift |
| `slings exam --code --sling --result [--examined-on] [--notes]` | Record an examination |
| `slings report` | Census, exam-due and quarantined slings |
| `tips create --code --tip-type [--batch] [--cost-cents] [--notes]` | Register a thermocouple tip |
| `tips list [--status]` | List tips, optionally by status |
| `tips show CODE` | Show one tip with its reading |
| `tips reading --code --tip --heat --reading-c --verdict [--read-on] [--notes]` | Consume a tip |
| `tips report` | Verdict mix and suspect batches |
| `adjustments items` | Adjustment profile per item |
| `adjustments report` | Net shrinkage, gross churn, repeat items |
| `warranty-analytics customers` | Claim profile per customer |
| `warranty-analytics report [--as-of]` | Open claims, confirmation rate, cost |
| `rods create --code --material --rated-heats [--cost-cents] [--notes]` | Register a stopper rod |
| `rods list [--status]` | List rods, optionally by status |
| `rods show CODE` | Show one rod with heats served |
| `rods heat --code --rod --heat --verdict [--used-on] [--notes]` | Record a heat served |
| `rods report` | Census and replacement-due rods |
| `training-analytics courses [--as-of]` | Pass rate and expiries per course |
| `training-analytics report [--as-of]` | Expired and expiring certifications |
| `receipt-analytics suppliers` | Receipt mass and coverage per supplier |
| `receipt-analytics report` | Uncertified receipts named with mass |
| `payment-analytics methods` | Payment value per method |
| `payment-analytics report` | Unallocated cash named per payment |
| `credit-analytics reasons` | Credit value per reason |
| `credit-analytics report` | Unreferenced credit notes named |
| `audit-analytics actors` | Audit entries per actor |
| `audit-analytics entities` | Audit entries per entity kind |
| `audit-analytics actions` | Audit entries per action |
| `audit-analytics daily` | Audit entries per day |
| `audit-analytics report` | Audit concentration report |
| `scrap-analytics reasons` | Scrap quantity per reason code |
| `scrap-analytics steps` | Scrap quantity per step |
| `scrap-analytics lots [--limit]` | Lots carrying the most scrap |
| `scrap-analytics report` | Scrap concentration report |
| `charge-analytics kinds` | Charge mass and cost per material kind |
| `charge-analytics heats` | Charge cost per heat |
| `charge-analytics report` | Charge mix and returns share |
| `invoice-analytics customers` | Billed and outstanding per customer |
| `invoice-analytics statuses` | Billed value per invoice status |
| `invoice-analytics overdue [--as-of]` | Invoices past due with money outstanding |
| `invoice-analytics report [--as-of]` | Billing and collection report |
| `shipment-analytics customers` | Packing share per customer |
| `shipment-analytics carriers` | Gross weight per carrier |
| `shipment-analytics transit [--as-of]` | Dispatched but undelivered shipments |
| `shipment-analytics report [--as-of]` | Dispatch and packing report |
| `line add --code --name [--shift-minutes] [--downtime-minutes]` | Create a moulding line |
| `line show CODE` | Show one line with stations |
| `line list [--status]` | List lines with station and operator counts |
| `line set-status CODE active\|maintenance\|retired` | Set line status |
| `line station-add CODE --station-code --sequence --kind --cycle-seconds [--operators] [--parallel-units]` | Add a station at a sequence position |
| `line balance CODE --demand` | Takt, station loads, bottleneck, capacity; exit 1 if short |
| `line report --demand` | Every active line against one demand; exit 1 if flagged |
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

## Charge-material inventory

Material lots are received with supplier, grade, certificate chemistry and
cost per kilogram. `material charge` draws a planned heat's charge from
stock oldest-first (`--kind`, FIFO) or from one named lot (`--lot`); each
lot drawn becomes its own charge line at that lot's cost. Insufficient
stock, a full furnace, or a lot tied to another alloy fail with nothing
written. `material adjust` records stocktake corrections with a reason;
`material report` values remaining stock exactly (whole cents plus the
milli-cent remainder) and lists lots at or below their reorder level.

## Energy

Meter readings are cumulative kWh per furnace, ladle or treatment unit and
must not run backwards. `energy record` attributes exact kWh (stored as
integer milli-kWh) and a price per kWh to a melted/poured heat or a
running/completed treatment cycle. `energy per-tonne` reports heat energy
per tonne of charge by alloy over a period; `energy allocation` splits
heat energy across orders by allocated mold mass (largest-remainder, so
totals sum exactly), attributes cycle energy to the lot's order, and
reports heat energy with no allocated molds as unallocated.

## Maintenance

Preventive plans (`plan-maint`) fire on a calendar interval, heats since
the plan last ran, or lining remaining at/below a threshold;
`plan-maint generate` raises work orders for due plans and is idempotent.
A breakdown work order takes its asset out of service at once; planned
work does so when it starts. An asset in maintenance or relining cannot
take new heats, pours or treatment cycles. Completing a reline records
the old lining's heats and resets the counter; downtime is recorded on
completion and summarised by `work overdue`.

## Bundles

`export` writes a version 9 JSON bundle covering reference data, orders,
heats, production (molds, cores, ladles, pours, lots and route steps),
treatment, inspection and nonconformances, charge-material inventory,
energy, maintenance, rate cards, quotations, suppliers, purchase orders
and goods receipts, shipments, invoices, credit notes, payments, the
production calendar, scrap events, molding sand, spectrometer readings
and heat decisions, employees, shifts, rosters and labour bookings,
safety records, customer returns, tooling profiles, inspections,
repairs, dimensions and usage, core machines, recipes, production,
issues and assembly checks, refractory materials, furnace campaigns,
consumption, lining and power readings, SPC series and points, count
sessions, lines, schedules and inventory adjustments, standard costs
and cost rates, part revisions and engineering changes, warehouse bins,
finished stock, movements and dispatch staging, instruments and
calibrations, supplier audits, approvals and corrective actions,
training courses, records and competency requirements, controlled
documents with approvals, links and usage, waste records, utility
readings and environmental targets, recall drills, FMEA studies and
control plans, pack specifications, packed units and label checks,
internal audits and findings, measurement studies and readings, PPAP
submissions and elements, customer complaints, APQP programmes,
deliverables, gates, milestones and launch readiness, quality-cost
entries and targets, energy budgets, reviews and actions, supplier
development plans, visits, improvement projects and phase-outs, charge
profiles and MRP runs, capacity resources, routings, scenarios and
evaluations, customer scorecards, warranty claims, containment plans
and inspections, shift records and downtime, LPA schedules, questions
and completions, heat-treatment qualifications and surveys, customer
quality agreements with clauses and reviews, calibration uncertainty
budgets and components, moulding lines and stations, supplier PPAP
submissions, and the audit trail — all by
business code, never row ids. `import` also accepts version 1, 2, 3, 4,
5, 6, 7 and 8 bundles;
sections they do not carry import as empty. Import runs in one
transaction with a savepoint per row: good rows land, bad rows are
reported by section and index, and any rejection makes the import partial
(exit 1). Imported audit rows are appended; the existing trail is never
wiped.

Every import is recorded as a pipeline run keyed by the SHA-256 of the
bundle's canonical JSON. Re-importing a bundle that already completed
is a no-op reporting the earlier run, so a pipeline step can be retried
safely after a crash or a duplicate delivery; a partial run records
its error count and may be retried. `pipeline run-list`, `run-show`
and `report` read that lineage back.
