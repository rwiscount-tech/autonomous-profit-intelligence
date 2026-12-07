# Synthetic enterprise data

Meridian Retail Group is a fictional retailer. All records are generated locally. This operational financial simulation covers selected reconciliations. Its scope excludes a general ledger, tax, inventory roll-forward, GAAP and IFRS financial statements, foreign exchange, and causal estimates of promotional lift.

## Profiles and calibration

| Profile | Stores | Vendors | Products | Background sales facts in 24 months | Cases per category, per class |
| --- | ---: | ---: | ---: | ---: | ---: |
| Small | 18 | 12 | 96 | 420 | 5 |
| Demo | 1,500 | 800 | 10,000 | 185,000 | 10 |
| Evaluation | 1,500 | 800 | 10,000 | 185,000 | 10 by default, configurable |

The default seed is 482391 and the default reporting period is January 2023 through December 2024. Start dates are calendar month boundaries. Durations range from 2 to 60 months. Evaluation can use an independent seed and separate counts for expense, procurement, and margin cases. Each category count controls both the genuine and the matched benign population. Dates have day precision and periods use exclusive end dates.

Sales sample unique store, SKU, day, and channel combinations. Category mix is weighted, high-velocity assortments rotate, and seasonality, holiday demand, and store volume vary. Some products have approved promotions. Online records carry variable delivery costs, and selected sales produce proportional returns after five days. This sampling keeps combinations sparse.

The generator estimates unscaled net sales for the latest complete 12 months, including ordinary refund shares dated when the return would occur. It derives a quantity multiplier from the target, rounds units to whole quantities, computes actual discounts and returns to cents, and adds the bounded case cohorts. Demo and evaluation target USD 2 billion within a 5% annual tolerance. Small targets USD 5 million. Shorter periods use a prorated calibration target and omit annual API metrics.

Procurement covers representative annual product replenishment orders with a buffer above observed sales. Rates change at effective-date boundaries with lower prices at the per-line quantity threshold. Recurring services use one underlying vendor invoice per expense record.

## Data model and fact granularity

| Tables | Grain and purpose |
| --- | --- |
| dataset | One active operational metadata record and canonical fingerprint |
| enterprise, store, vendor, category, product | One row per master record |
| contract, term, authorized_exception | One vendor agreement, one rate interval per contract and product, and one approved time-bounded price exception |
| purchase_order, purchase_line | One order and one authorized ordered product line. Generated orders contain one line. |
| invoice, invoice_line | One payable and one billed line. Generated invoices contain one merchandise or service line. |
| adjustment | One signed invoice credit or rebate with a posting date |
| payment, allocation | One cash disbursement and one allocation per payment and invoice pair. Generated disbursements each have one allocation. |
| expense_category, expense | One classification and one charge per store, service, billing period, and invoice |
| promotion | One dated product offer with an approved discount ceiling and stacking policy |
| sale | One daily store, SKU, and channel aggregate. Units represent aggregate sales activity. |
| refund | At most one aggregate return event per sale, with date, units, refund, and cost recovery |
| fulfillment | One aggregated variable delivery charge per online sale with the applicable approved amount |

The API's fact count sums purchase orders, order lines, invoices, invoice lines, adjustments, payments, allocations, expenses, sales, fulfillment, and refunds. Headers and lines contribute separately to this volume metric. Financial calculations use the grain of each measure.

```mermaid
erDiagram
    ENTERPRISE ||--o{ STORE : operates
    ENTERPRISE ||--o{ VENDOR : trades_with
    CATEGORY ||--o{ PRODUCT : classifies
    VENDOR ||--o{ CONTRACT : signs
    CONTRACT ||--o{ TERM : defines
    PRODUCT ||--o{ TERM : priced_by
    TERM ||--o{ AUTHORIZED_EXCEPTION : permits
    PURCHASE_ORDER ||--o{ PURCHASE_LINE : contains
    TERM ||--o{ PURCHASE_LINE : prices
    PURCHASE_LINE o|--o{ INVOICE_LINE : billed_on
    INVOICE ||--o{ INVOICE_LINE : contains
    INVOICE ||--o{ ADJUSTMENT : credited_by
    PAYMENT ||--o{ ALLOCATION : distributes
    INVOICE ||--o{ ALLOCATION : settles
    INVOICE ||--o| EXPENSE : supports
    STORE ||--o{ SALE : records
    PRODUCT ||--o{ SALE : sold_as
    PROMOTION o|--o{ SALE : applies_to
    SALE ||--o| REFUND : returned_through
    SALE ||--o| FULFILLMENT : delivered_through
```

## Accounting and reconciliation

Amounts use PostgreSQL NUMERIC(18,2) and Python Decimal. Quantities are positive whole units. Rounding to cents on returns uses half-up rounding.

| Measure | Definition |
| --- | --- |
| Gross sales | Posted list price times units on the sales date |
| Discounts | Booked reductions to gross sales, inclusive of any stacking component |
| Refunds | Proportional net proceeds refunded on the return date, using the original realized discount |
| Net sales | Gross sales less discounts and refunds |
| Gross COGS | Effective standard acquisition rate at the modeled replenishment tier times sold units |
| Returned inventory cost recovery | Proportional gross COGS reinstated on the return date |
| Recognized COGS | Gross COGS less returned inventory cost recovery |
| Variable fulfillment costs | Booked delivery charges recognized with the original sale |
| Contribution profit | Net sales less recognized COGS and variable fulfillment costs |
| Contribution margin | Contribution profit divided by net sales and reported to two decimal percentage points |
| Operating expenses | Net invoices linked to service expenses, recognized at billing-period start. Credits are assigned to the original payable. |
| Procurement commitments | Authorized order quantities times approved order unit rates |
| Invoiced procurement expenditure | Merchandise invoice lines plus signed invoice credits |
| Procurement cash settlement | Payment allocations to merchandise payables according to payment date |
| Invoice settlement | The net payable and allocated cash determine unpaid, partial, settled, or overpaid status |

Contract validity, exceptions, and tiers are evaluated on the order date. A valid exception overrides the quantity tier. Header totals reconcile to lines plus adjustments, and every disbursement reconciles to its allocations, even when repayment would be needed. Orders, supplier invoices, and cash settlements are three stages of the same obligation. Contribution includes recognized COGS once and operating expenses are reported separately.

PostgreSQL enforces keys, date ordering, positive quantities, and money precision. The validator checks invoice and payment reconciliation, contract terms and scope, exceptions, billed quantities, service dates and ledger amounts, booked COGS, promotion links, proportional return amounts, master and fact scale, annual calibration, and the persisted fingerprint.

## Cases, manifests, and roles

Expense cases include duplicate or similar bills, overlapping service periods, duplicate settlement, valid installment plans, and credits. Procurement includes in-force amendments, surcharges, price changes, volume tiers, repeated overcharging, and credited amounts. Margin includes promotion caps, discount stacking, approved loss leaders, and fulfillment policy variances. The exact margin case impact compares the booked value with the authorization for observed units. It carries no claim about causal lift or recoverable cash.

The isolated JSON manifest includes schema version, configuration, seed, business fingerprint, case IDs, dates, linked evidence, reason, label, exposure keys, and assumptions. Exact impacts are classified as unpaid invoiced exposure, realized cash overpayment, or booked contribution policy variance. Benign comparisons have no attributed impact. Isolated validation recalculates those amounts from linked records and rejects duplicated exposure keys. Overrides to case distribution exist solely in the manifest.

Generation shuffles case creation, uses the same generic business names and reference formats, and assigns opaque deterministic UUIDs from a separate random stream. Rows are inserted by UUID order. The fingerprint hashes canonical values by table and primary key, with cents, dates, and UUIDs normalized. It excludes metadata and ground truth. Reproducibility is verified on the project Python runtime. Humans can inspect the public source. Evaluation isolation is a runtime boundary.

The normal backend image excludes the generator and isolated tests. A named volume mounted only in the opt-in data tool holds the mode-0600 manifest files in a mode-0700 directory. The bootstrap administrator provisions three roles. The owner migrates and writes the enterprise schema. The normal application reads business tables plus active reporting period and enterprise ID. The future investigation role reads the explicitly granted business tables and lacks all metadata privileges. Neither read role can write or gain schema ownership.

Generation acquires a transaction-scoped advisory lock, inserts in batches, verifies persisted facts, and writes an immutable fingerprint-named manifest before committing. Database failures roll back the replacement and can leave an unreferenced manifest. Identical configuration is a verified no-op. Explicit regeneration replaces only a validated existing dataset in one transaction and retains older isolated manifests.
