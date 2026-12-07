# Financial evaluation methodology

## Historical harness

The generator creates paired genuine and benign cases from structured invoice, contract, payment, sale, and approval data. Ground truth is determined from the planted authorization and accounting rules, not inference. The source fingerprint covers business rows and excludes manifest labels. The isolated scorer reads an immutable manifest only after capture. It matches by domain and overlapping reporting window, then ranks matching economic keys, source citations, and entity agreement in that order. Ties remain ambiguous. Multi-invoice events can match multiple distinct findings but contribute one labeled event to a confusion matrix. The scorer sums their classified amounts while skipping overlapping economic keys. It reports unmatched findings separately, so unknown cases cannot silently increase measured labeled precision.

Baseline screening includes retained legitimate, insufficient, and candidate dispositions. A screening positive is therefore a signal requiring review, irrespective of its later disposition. Supported discovery uses only supported candidates. Verification uses accepted, freshly reconstructed results. A benign case without a signal is a labeled negative, distinct from affirmative clearance. Exposure accounting uses eligible reconciled identities, independent of the number of discovery and verification attempts.

The original demonstration and alternate-seed results are preserved in Phase 3 and Phase 5 reports. The alternate seed was already inspected and scored in those phases and is historical evaluation evidence. Phase 7 uses a newly composed challenge followed by measured fixes on the same frozen suite. It is development evaluation, with no claim of untouched post-fix holdout performance.

## Phase 7 challenge

The dedicated PostgreSQL databases contain the same fictional row set generated with seed `700031` using the small profile and two reporting years. It combines partial settlements and credits in overlapping service periods, ambiguous expense allocations, multi-line invoices with a legitimately priced line adjacent to a disputed line, split payments, volume tiers, credits, approved exceptions, genuine and authorized promotional outcomes, refunds posted in later months, and changes to both booked and authorized fulfillment costs. Conflicting quantities and missing promotion approval produce separate ambiguous cases. Six initially seeded cases are selected and transformed into ambiguous fixtures before the dataset is frozen. The total population is 30 genuine, 30 benign, and six ambiguous cases.

The schema does not represent cash reversals as negative payments, free-form supplier notes, or retroactive authorization metadata beyond effective dates and structured exceptions. Those behaviors require a richer source model. The suite evaluates partial collection and invoice credits without treating them as cash reversals. Application defenses against untrusted narrative fields are tested with controlled markers. No production schema was expanded for these fixtures.

The tools container hashes the ordered business tables, persists the rows, hashes the actual persisted tables again, and freezes the manifest. Each subsequent identical-generation run checks both digests. The application capture runs without the evaluation mount or evaluator package and under the normal application role. No provider key is present. The evaluation container receives the capture on stdin and mounts the manifest read-only with network disabled. The scan results retain opaque challenge case IDs, classifications, and discrepancies without exposing original business record UUIDs or the full manifest. The frontend receives an independently typed aggregate export that drops case details and unknown metadata.

## Measures and denominators

| Measure | Definition |
|---|---|
| TP, FP, TN, FN | Counts of conclusively labeled economic events at each evaluation stage. Ambiguous labels are excluded from these matrices and reported separately. |
| Precision, recall, F1 | TP divided by predicted positives, TP divided by known genuine cases, and 2TP divided by 2TP + FP + FN. A zero denominator gives null. |
| Root-cause accuracy | Fraction of true-positive events whose matched supported or accepted findings all satisfy the frozen coarse root mapping. |
| Financial classification accuracy | Fraction of true-positive events with an exact match between nonzero expected and actual classification sets. Amount accuracy is separate. |
| Absolute classified error | Sum of absolute USD differences across classifications per genuine event. Missed cases receive zero classified dollars. Mean and maximum use all genuine events. |
| Relative financial error | Total absolute classified USD error divided by total absolute labeled genuine USD exposure. Over- and understatements cannot offset across cases or classifications. |
| Unsupported verified findings | Accepted findings matched to benign or ambiguous cases. Unmatched and tied accepted findings are reported separately as unadjudicated. |
| Verified traceability | Accepted findings whose cited source IDs can all be resolved in the same read-only PostgreSQL runtime dataset. |
| Duplicate accounting | Repeated keys among eligible, counted portfolio records. Multiple candidate IDs and multiple support sources per opportunity do not represent duplicate accounting. |
| Portfolio aggregation error | Absolute by-class difference between the sum of eligible list entries and the aggregate API response. |
| Structured claim check | Persisted investigation findings and calculations must match successful MCP result envelopes linked by the report. This check does not establish real-world causality or independently prove every narrative sentence. |

Benchmark intervals include request/response overhead over localhost inside the isolated runtime, except reconciliation measured within the write transaction. Expensive stateful operations use small sequential samples. No production capacity conclusion follows from those measurements. See the [Phase 7 validation report](phase-7-validation.md).
