# Evaluation evidence

The evaluation measures labeled synthetic economic events. The screening denominator includes benign cases that were correctly flagged for review and later cleared. Supported and verified classifications use conclusive labeled positives and negatives. Ambiguous cases are reported separately. See [definitions, denominators, and matching rules](evaluation-methodology.md).

| Evaluation pass | Genuine / benign / ambiguous | Verified genuine events | Verified benign positives | Verified ambiguous positives | Exact classified amount matches |
|---|---:|---:|---:|---:|---:|
| Original demonstration | 30 / 30 / 0 labeled | 30/30 | 0 | Unmeasured | 30/30 |
| Previously evaluated alternate seed | 30 / 30 / 0 labeled | 30/30 | 0 | Unmeasured | 30/30 |
| Phase 7 challenge before fixes | 30 / 30 / 6 | 27/30 | 0 | 2 | 25/30 |
| Phase 7 challenge after both fixes | 30 / 30 / 6 | 30/30 | 0 | 0 | 28/30 |
| Phase 7B confirmation first pass | 30 / 30 / 6 | 30/30 | 0 | 0 | 30/30 |

On the independent first pass, supported discovery and verification each had 30 true positives, 30 true negatives, zero false positives, and zero false negatives among the conclusive labels. Precision, recall, and F1 were 100% in that population. All 32 accepted findings traced to PostgreSQL and replayed with unchanged identities and amounts. Two genuine procurement events each involve two separate invoice obligations, so 30 events produce 32 findings. No duplicate economic keys were counted and the independently summed portfolio differed from the aggregate API by $0.00. [Full confirmation and fingerprints](phase-7b-validation.md)

## Corrections and preserved history

Phase 7 found two ambiguous expenses counted as cash when the allocations exceeded the recorded payment amount. The fix validates the combined allocations for each payment. Procurement screening also passed only flagged lines on some multi-line invoices. It now reloads all relevant invoice lines before classification. The pre-fix and intermediate scores are preserved. [Phase 7 case artifacts and audit trail](phase-7-validation.md)

The frozen Phase 7 fixture expected $631.13 and $1,060.50 in cash exposure on two service overlaps. Independently reconstructed and verified amounts were $294.53 and $494.90. Omitted existing supplier credits inflated the frozen cash expectations. Outstanding balances reconciled and the historical labels were retained. The separate confirmation fixture froze its credit-inclusive labels before running. [Reconciliation details](phase-7b-validation.md#two-expense-discrepancies)

## Reproduce

From the [local Docker setup](local-development.md), the original fingerprint can be verified in the tools container:

```bash
docker compose --profile data run --rm -T data validate --with-manifest --reproduce
```

For a fresh isolated confirmation, use the dedicated database and commands in the [closeout reproduction section](phase-7b-validation.md#file-inventory-and-reproduction-commands). The application capture is separate from the scorer. The scorer runs without network access and receives a read-only evaluation manifest mount. Only typed aggregate results reach the frontend.

Further evidence is in the [original and alternate evaluation](phase-3-validation.md), [verification validation](phase-5-validation.md), [live regression](phase-5b-validation.md), [challenge evaluation](phase-7-validation.md), and [independent closeout](phase-7b-validation.md). Synthetic results do not establish real-world audit accuracy, and the small number of historical live inference runs cannot establish sustained latency or cost.
