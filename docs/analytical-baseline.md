# Deterministic analytical baseline

The FastAPI application runs reusable SQLAlchemy read queries and deterministic Decimal calculations against the active synthetic enterprise. Enterprise Audit invokes the baseline synchronously. The output contains signals, supported candidates, legitimate activity, or insufficient evidence. Independent verification, portfolio approval, and realization are later activities. Analytical execution uses the existing application role with explicit repeatable-read, read-only transactions.

## Interfaces

| Method and path | Purpose |
| --- | --- |
| GET /api/v1/analytics/capabilities | Deterministic capability inventory |
| POST /api/v1/analytics/baseline/run | Scope, signals, candidate results, evidence, and separate observed exposure totals |
| POST /api/v1/analytics/comparison | Contribution summaries across enterprise, category, product, store, region, and promotion, plus comparable-period margin and procurement bridges |
| POST /api/v1/analytics/impact/scenario | Explicit conservative, base or optimistic financial assumptions and deterministic modeled outputs |

An empty baseline request uses the active reporting period. Supply a half-open period, categories, vendor/product/store filters, a currency materiality threshold, and a limit per classification as needed. Filters lacking attribution generate an explicit limitation. The baseline reports selected candidates and classified signals, with thresholds and bounds. Period comparisons use two explicitly specified, nonoverlapping windows. The comparison flags sufficiently material relative and absolute movements and suppresses relative measures on a small denominator.

## Expense

Candidates are blocked by vendor, date proximity, indexed service scope, invoice reference prefix or normalization, and linked purchase lines. Exact and near references are compared with line signatures and service or order evidence. A supported duplicate requires scope or order evidence in addition to an amount match. A separate period, separate scoped service, distinct order, or a fully credited and unpaid correction supports a legitimate disposition. A reference match with insufficient scope evidence stays insufficient. Overlap uses the second service invoice's daily prorated amount for overlapping days, reduced by recorded credits. Full repeated billing of the same ordered quantities supports the full second charge, subject to credits. Ordinary installments are aggregates per obligation. A cash allocation above its net payable is observed cash excess. Unpaid duplicate obligations remain outstanding exposure. Credits and allocations are cut off at the exclusive period end. A posted credit reduces the payable. Confirmation of refunded cash requires a separate settlement record.

## Procurement

The order date selects the one active vendor and SKU contract term, using half-open contract and term validity. An active, matching approved exception supersedes tier pricing. The eligible order quantity selects the threshold tier. Ambiguous contracts, incomplete quantity attribution, or an invalid approval produce an insufficient-evidence disposition. The gross variance extends positive billed-rate differences over eligible quantities. The conservative estimate applies invoice credits first to that excess. When payment allocation is at invoice level, the paid floor is the cash beyond the undisputed invoice amount and the ceiling is the lesser of allocated cash and net excess. The report classifies the floor as observed excess cash and the complementary amount as outstanding, with attribution bounds for both. Multi-line proportional attribution is shown as an estimate in the evidence. Reused order quantities require reconciliation with the underlying invoice lines.

The procurement bridge compares booked invoice extensions per SKU across reporting windows. It starts with the comparable cohort's baseline weighted average, attributes total quantity change at that average, then reprices the current mix at baseline SKU rates to isolate mix. Current quantities weight billed unit rate changes. The same calculation with recorded approved order rates distinguishes authorized changes from unexplained billed price effects. New and discontinued products are explicit. Credits are included when every invoice line is in the filtered scope and the credit was posted by that window's cutoff. The bridge measures recorded replenishment expenditure. No projection to all enterprise procurement is applied.

## Margin

Contribution follows the Phase 2 definition:

```
net sales = gross sales - discounts - refunds
recognized COGS = gross COGS - returned inventory cost recovery
contribution = net sales - recognized COGS - fulfillment
```

Returns and recovered COGS enter the period by return date, joined to the original sale dimensions. A zero or negative net sales denominator yields no percentage margin. The bridge separates comparable-unit volume, product mix at baseline direct contribution rates, weighted selling price, discounts, gross COGS and fulfillment, new or discontinued product activity, refunds, and inventory recovery. Any rounding or other residual appears explicitly. Both bridges use Decimal half-up cent rounding for displayed components.

Promotion policy compares booked discounts with the effective approval and uses the larger of the cap excess or prohibited stacked amount when these overlap. Approved negative contribution or stacking can be legitimate. The documented policy measure holds booked units fixed. A cohort contribution figure in sale evidence reflects booked refunds known at the cutoff. Fulfillment cost is first compared with the approved amount. An independent robust peer screen uses Q3 + 3×IQR by SKU, region, service level, and calendar month, with a minimum of eight observations. Peer deviations within approval need more evidence about operational requirements. Approved special service costs can be legitimate. Causal lift and avoidable service cost require evidence beyond the available peer data.

## Financial impact and exposure identity

The engine separates observed historical loss, preventable outstanding payment and observed policy variance. Scenario types further distinguish potential one-time recovery, estimated recurring gross savings, estimated incremental contribution, avoided future expenditure, released working capital or employee capacity, costs, first-year benefit, steady-state benefit, and realized benefit. Phase 3 provides modeled recovery and recurring savings when inputs support them. Baseline candidates carry no realized financial benefit. The additional classifications reserve distinct calculation semantics for capacity, capital, and observed variances.

Scenario recovery applies an explicit recovery rate to eligible historical loss. Net benefit uses the modeled recovery amount once. Recurring modeling requires at least two independently observed periods, comparable eligible units and a documented forecast basis, an explicit realization rate, and remaining contract duration. A flagged one-time obligation is eligible only for one-time modeling. Equivalent monthly benefits use the annual eligible-volume basis, with a separate first-year result that accounts for implementation delay and the end of the eligible contract. The named scenarios carry user-provided assumptions.

The model posts implementation costs at inception and other flows at month-end. Recovery posts in the assumed month after implementation if needed, and ongoing operating cost posts over active months. Without a recurrence basis, ongoing costs are modeled through the first year. ROI is first-year net benefit divided by positive implementation investment. Payback is the first nonnegative cumulative month in the modeled horizon when the terminal balance is nonnegative, with no result for zero investment or unrecovered cost. A full active year is required for a steady-state estimate.

Evidence names the actual source entity and record, accounting dates, selected fields, and supporting or contradictory purpose. Per-finding evidence and overall response sizes are bounded. A finding ID hashes the category, analytical subtype, and stable economic exposure keys such as invoice, invoice line, sale, and fulfillment ID. Identical candidates are collapsed. Aggregates retain one treatment per overlapping exposure set, conservatively excluding an overlapping finding from totals while preserving it for inspection. The reported classifications are separate measures.

## Evaluation design

Analysis runs first with the normal backend image, a read-only app role, and no manifest mount. The evaluator accepts the completed typed result from standard input, derives the filename from its business fingerprint, and then reads the separate read-only volume. The evaluation container has no network. The detector has no ground-truth package or expected cases. Provenance relies on the execution procedure and the matching fingerprint.

Each finding must share a relevant business record with a same-domain labeled case and have overlapping dates. Direct exposure or evidence identities are ranked, with entity scope as an additional comparison where available. Tied matches are treated as ambiguous. More than one finding can match a case with distinct underlying economic events, such as repeated invoice lines. Each labeled case is counted once. Financial estimation is evaluated after matching, by comparing aligned classifications and summing absolute errors within each case. The report includes errors over all genuine cases (including misses valued at zero) and matched genuine cases. Root agreement uses the expected financial mechanism at the level of service duplication, excess cash, pricing or tier, and promotion or fulfillment policy.

Detection metrics treat any matched retained signal as a positive at the screening stage. Classification metrics require a supported finding. Explicitly cleared benign cases are reported separately from benign cases with no candidate. Unmatched and ambiguous findings are reported separately from labeled false positives. The benign set is deliberately suspicious and represents only the labeled population. Recall may be limited by materiality, disclosure bounds, missing records, and the available policy representations. The independent holdout was generated in a separate database and assessed using the same rules and thresholds. See the [Phase 3 implementation report](phase-3-validation.md) for the measured results.
