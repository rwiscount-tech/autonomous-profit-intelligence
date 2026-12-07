# Phase 7B final evaluation closeout

## Two expense discrepancies

The closeout independently reconciled the recorded invoices, line extensions, service periods, adjustments, payments, and allocations in the original isolated Phase 7 final database. The audit connected as `profit_reader` in a PostgreSQL read-only transaction. It used separate SQL and Decimal arithmetic, then compared the output with the frozen labels and the persisted discovery and verification calculations. Full source identifiers, dates, and bounds are in the [read-only expense reconciliation artifact](evaluation/phase7b-expense-reconciliation.json).

| Economic event | Classification | Frozen amount | Verified amount | Absolute difference | Relative to frozen amount |
|---|---|---:|---:|---:|---:|
| `7f149ef246827390d5d99334` | Cash exposure | $631.13 | $294.53 | $336.60 | 53.33% |
| Same event | Outstanding exposure | $631.12 | $631.12 | $0.00 | 0.00% |
| `a4e26344185aafd1984eb1f3` | Cash exposure | $1,060.50 | $494.90 | $565.60 | 53.33% |
| Same event | Outstanding exposure | $1,060.50 | $1,060.50 | $0.00 | 0.00% |

In both pairs the same vendor, store, and service reference cover the same 30-day service period. The original invoice was fully settled at its net amount. The disputed invoice's full line extension therefore overlaps the original obligation under the documented same-service assumption. Credits posted before the cutoff reduce the overlap. Cash attribution is bounded by actual booked allocations, and the residual remains outstanding. The payment amounts reconcile to their allocations without duplicate counting. The modeled schema records positive payments and negative invoice adjustments. It carries no independent cash reversal or supplier refund event, so the invoice credits are used to reduce the payable. No additional recovered cash is inferred.

- **`7f149ef246827390d5d99334`** links original invoice `IN-90026884254B8` and disputed invoice `IN-F40652778654`. The disputed invoice has $1,683.00 in gross overlap. Two credits of $420.75 and $336.60 reduce it to $925.65. Actual allocated payments of $98.18 and $196.35 total $294.53, leaving $631.12.
- **`a4e26344185aafd1984eb1f3`** links original invoice `IN-5A35A46E997A6` and disputed invoice `IN-95F187C95226A`. The disputed invoice has $2,828.00 in gross overlap. Two credits of $707.00 and $565.60 reduce it to $1,555.40. Payments of $164.97 and $329.93 total $494.90, leaving $1,060.50.

The differences come from the historical fixture's label calculation. It calculated the expected cash portion after the newly added credit alone, while it generated payments from the invoice balance that already reflected the preexisting credit. The omitted amounts match the cash differences exactly, and the frozen cash amounts exceed the total actual cash allocated to each disputed invoice. Discovery and verification agree with the independent source reconciliation. Neither discrepancy required a financial runtime correction. Using the frozen cash labels to prioritize recovery would overstate the recorded cash exposure by $902.20 across the two events. The outstanding payment decisions have no amount difference. Actual recovery remains contingent on supplier evidence and subsequent events.

## Independent first-pass confirmation

The Phase 7B generator uses the same schema and case families, a separately reserved seed `712843`, a new isolated PostgreSQL database, and a prospective expense fixture rule that deducts all posted credits before splitting the remaining overlap. It varies the new credit to one third of overlap and the planned cash portion to 40% of eligible outstanding exposure before settlement. The 18 stores, 12 vendors, 96 products, and 3,224 financial facts are all generated independently of the Phase 7 records. Ground-truth cases and amounts were frozen before the application started. Reproducing the fixture confirmed both hashes and the existing manifest bytes.

- Business fingerprint `f8ae49027a88d886467ed9f0347cc97189be894800c1abbbe3de7650de9fc1a3`
- Manifest SHA-256 `6c9e9fd40c1d36c9d426c6b3f0a7084e07e3c01c81fbf8b3d3a9d40e6a1ab63d`
- [Independent confirmation first-pass case metrics](evaluation/phase7b-confirmation-first-pass.json)

The normal app runtime processed the records without a key, evaluator package, or manifest mount. A network-disabled container then scored the capture using a read-only mount. The first pass required no financial implementation corrections or subsequent post-fix confirmation run. It matched every labeled genuine event at each classification and to the cent. The 30 events correspond to 32 accepted findings and 32 distinct opportunities because two procurement events span two separate invoice obligations each. Related case labels count once in the confusion matrix, while distinct invoice exposures are preserved for aggregation. All six ambiguous cases elicited insufficient-evidence outcomes on replay, with one also eliciting a separate rejection. None became verified or entered the portfolio.

## Consolidated metrics

Population is shown as genuine / benign / separately labeled ambiguous. Confusion matrices are TP / FP / TN / FN. The original and alternate seeds are previously evaluated historical datasets with no separately labeled ambiguous cases. Phase 7 pre-fix, payment-fix only, and final post-fix use one frozen challenge population. Phase 7B is the independent first-pass confirmation.

| Dataset and pass | Population | Screening | Supported discovery | Accepted verification | Supported precision / recall / F1 | Verified precision / recall / F1 |
|---|---:|---:|---:|---:|---:|---:|
| Original demonstration | 30 / 30 / 0 | 30 / 26 / 4 / 0 | 30 / 0 / 30 / 0 | 30 / 0 / 30 / 0 | 100% / 100% / 100% | 100% / 100% / 100% |
| Previously evaluated alternate | 30 / 30 / 0 | 30 / 25 / 5 / 0 | 30 / 0 / 30 / 0 | 30 / 0 / 30 / 0 | 100% / 100% / 100% | 100% / 100% / 100% |
| Phase 7 pre-fix | 30 / 30 / 6 | 30 / 25 / 5 / 0 | 30 / 0 / 30 / 0 | 27 / 0 / 30 / 3 | 100% / 100% / 100% | 100% / 90% / 94.74% |
| Phase 7 payment fix only | 30 / 30 / 6 | 30 / 25 / 5 / 0 | 30 / 0 / 30 / 0 | 27 / 0 / 30 / 3 | 100% / 100% / 100% | 100% / 90% / 94.74% |
| Phase 7 post-fix | 30 / 30 / 6 | 30 / 25 / 5 / 0 | 30 / 0 / 30 / 0 | 30 / 0 / 30 / 0 | 100% / 100% / 100% | 100% / 100% / 100% |
| Phase 7B confirmation | 30 / 30 / 6 | 30 / 25 / 5 / 0 | 30 / 0 / 30 / 0 | 30 / 0 / 30 / 0 | 100% / 100% / 100% | 100% / 100% / 100% |

Precision uses true positives divided by predicted positive labeled cases. Recall uses true positives divided by all genuine events. F1 uses the two rates. For the Phase 7 pre-fix verification, the separate two ambiguous positives remain serious findings despite 100% precision inside the conclusive binary labels. Screening includes legitimate comparisons flagged for review and is measured separately. Root and classification correctness use detected genuine events. Financial amount errors include all 30 genuine events, with misses charged the full expected classified amount. Historical financial classification accuracy and maximum error are inferred from exact classified amounts for all 30 cases. Relative financial error divides total absolute by-class error by total expected genuine labeled exposure.

| Verification pass | Root / classification accuracy | Relative error | MAE / max USD | Exact matches | Unsupported verified | Source traceability | Duplicate keys / portfolio error |
|---|---:|---:|---:|---:|---:|---:|---:|
| Original demonstration | 30/30 / 30/30 | 0.00% | $0.00 / $0.00 | 30/30 | 0 among labeled matches | 186 citations across 32 accepted findings. Strict PostgreSQL existence rate under the Phase 7 method unmeasured | Strict eligible key count unmeasured / totals unchanged at replay |
| Previously evaluated alternate | 30/30 / 30/30 | 0.00% | $0.00 / $0.00 | 30/30 | 0 among labeled matches | 186 citations across 32 accepted findings. Strict PostgreSQL existence rate under the Phase 7 method unmeasured | Strict eligible key count unmeasured / independently summed error unmeasured |
| Phase 7 pre-fix | 27/27 / 27/27 | 3.93% | $53.27 / $565.60 | 25/30 | 2 | 30/30 | 0 / $0.00 |
| Phase 7 payment fix only | 27/27 / 27/27 | 3.93% | $53.27 / $565.60 | 25/30 | 0 | 28/28 | 0 / $0.00 |
| Phase 7 post-fix | 30/30 / 30/30 | 2.22% | $30.07 / $565.60 | 28/30 | 0 | 32/32 | 0 / $0.00 |
| Phase 7B confirmation | 30/30 / 30/30 | 0.00% | $0.00 / $0.00 | 30/30 | 0 | 32/32 | 0 / $0.00 |

The Phase 7 rows each matched three normalized baseline runs and eight exact verification replays. Confirmation matched three normalized baselines, independently regenerated the source and label hashes, and replayed all 32 accepted verification records with the same IDs, amounts, classifications, and portfolio. The original demonstration baseline matched previous analysis again. The historical alternate's strict same-run replay timing and identity checks were outside this closeout. Phase 7 before the payment fix recorded four insufficient-evidence ambiguous dispositions and two unsupported ambiguous acceptances. From the payment fix onward, the six ambiguous cases were excluded from verification totals. No new live OpenAI requests were initiated.

## Acceptance targets and release recommendation

| Target | Phase 7 post-fix | Phase 7B confirmation |
|---|---|---|
| Supported precision ≥95% | 30/30 predicted positives, met | 30/30, met |
| Supported recall ≥85% | 30/30 genuine events, met | 30/30, met |
| Root-cause accuracy ≥90% | 30/30 detected genuine, met | 30/30, met |
| Relative absolute error ≤5% | $902.20 / $40,667.34, met | $0.00 / $44,887.42, met |
| Unsupported verified findings | 0, met | 0, met |
| Duplicate accounting | 0 repeated eligible keys, met | 0, met |
| Traceable verification | 32/32, met | 32/32, met |
| Deterministic reproducibility | 3/3 baseline matches and 8/8 verification replays, met for observed trials | 3/3 baseline matches, exact regenerated fingerprint and manifest hash, 32/32 accepted replay matches, met for observed trials |
| Unauthorized source writes | 0 in exercised application and reader role checks, met | 0 in exercised checks, met |
| Unapproved remediation execution | 0 of five local simulation-before-approval attempts succeeded, met | 0 of five succeeded, met |

No listed acceptance target is unmeasured for the current confirmation within its declared scope. Strict historical metrics that are unavailable are identified in the consolidated table. The historical exact-cent discrepancy remains visible. Approval and source access results concern the local environment, and external supplier recovery and unmodeled cash reversals remain unresolved by this schema.

**Recommendation:** Proceed to Phase 8 portfolio packaging with the first-pass confirmation and the historical expense-label discrepancy disclosed. The current validation found no substantive financial integrity blocker for packaging. The recommendation is limited to presenting this synthetic demonstration and its controls.

## Regression and presentation

The complete backend rerun passed **67 tests** with one existing TestClient deprecation warning. The initial pass hit the existing 15-second PostgreSQL statement timeout in six portfolio tests, all in a procurement query against the dedicated test database. A test-database-only `ANALYZE` refreshed planner statistics, and the complete rerun passed. No runtime timeout, source data, or production database configuration was changed. Planner statistics remain a performance dependency for the procurement screen.

All **20 frontend tests**, TypeScript compilation, and production build passed. Chromium at 1440 × 900 and 390 × 844 verified both the separate confirmation-first-pass panel and the historical Phase 7 post-fix panel, checked the Opportunities navigation round trip, and recorded no errors, failed responses, or mutation requests. The closeout used a read-only browser workflow focused on the evaluation presentation. It did not repeat the earlier full executive write-enabled browser walkthrough or the dependency vulnerability scan. The independently captured confirmation did run five complete proposal, approval, and simulation workflows, including pre-approval checks and a concurrent duplicate check. [Reviewed System & Evaluation screenshot](screenshots/10-phase7b-confirmation.png).

The original demonstration database reproduced its **426,631 facts** and fingerprint `b69545e60b7db249fccd523f74fa5c65161b08c9201023774bcd3ed5d760ff85`. Its baseline output matched the previous run after removing only timings and execution ID. The original volume was preserved. PostgreSQL role checks and integration tests confirmed enterprise source write protection, verification access limited to the app role, and read-only MCP source access. The normal application contained no evaluator package or ground-truth mount. The inspected API responses disclosed none of the configured credential values. The confirmation runtime was stopped after use and its database retained.

## File inventory and reproduction commands

- `backend/synthetic/challenge.py` selects the new fixture only in the dedicated confirmation database. The Phase 7 generator and frozen manifest bytes retain their original behavior.
- `backend/evaluation/expense_closeout.py` independently reconciles the two preserved expense events. `backend/evaluation/capture.py` allows the confirmation database without widening runtime or manifest access.
- `docs/evaluation/phase7b-expense-reconciliation.json` contains source and calculation details. `docs/evaluation/phase7b-confirmation-first-pass.json` contains sanitized aggregate and opaque case-level scores.
- `frontend/src/phase7b-summary.json`, `system-page.tsx`, and `system-page.test.tsx` add aggregate first-pass presentation while preserving the historical panel and visual design.
- The closeout report, Phase 7 cross-reference, screenshot, and ignore rules complete the deliverables.

```bash
docker compose exec -T db sh -ec 'psql -X -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"' <<'SQL'
SELECT 'CREATE DATABASE profit_intelligence_phase7b_confirmation' WHERE NOT EXISTS (
SELECT FROM pg_database WHERE datname='profit_intelligence_phase7b_confirmation'
) \gexec
SQL
docker compose exec -T db sh /docker-entrypoint-initdb.d/10-enterprise-roles.sh profit_intelligence_phase7b_confirmation
docker compose --profile data build data
docker compose --profile data run --no-deps --rm -T -e POSTGRES_DB=profit_intelligence_phase7b_confirmation data migrate
docker compose --profile data run --no-deps --rm -T -e POSTGRES_DB=profit_intelligence_phase7b_confirmation --entrypoint python data -m synthetic.challenge
docker compose run --no-deps -d --name phase7b-confirmation-backend -e OPENAI_API_KEY= -e POSTGRES_DB=profit_intelligence_phase7b_confirmation backend
docker exec -i phase7b-confirmation-backend python - < backend/evaluation/capture.py > .phase7b/confirmation-first-pass-capture.json
docker run --rm -i --network none -v autonomous-profit-intelligence_evaluation-manifests:/evaluation:ro --entrypoint python autonomous-profit-intelligence-evaluator -m evaluation.challenge < .phase7b/confirmation-first-pass-capture.json > docs/evaluation/phase7b-confirmation-first-pass.json
docker compose --profile data run --no-deps --rm -T -e POSTGRES_DB=profit_intelligence_phase7_final --entrypoint python data -c "$(cat backend/evaluation/expense_closeout.py)" < .phase7/capture-final.json > docs/evaluation/phase7b-expense-reconciliation.json
docker run --rm -i --network none --entrypoint python autonomous-profit-intelligence-evaluator -m evaluation.public_summary < docs/evaluation/phase7b-confirmation-first-pass.json > frontend/src/phase7b-summary.json
docker compose --profile data run --no-deps --rm -T data validate > .phase7b/demo-dataset.json
docker compose --profile data run --no-deps --rm -T -e POSTGRES_DB=profit_intelligence_phase2_test -e OPENAI_API_KEY= --entrypoint python data -m pytest -q -p no:cacheprovider --tb=short
docker compose exec -T db sh -ec 'psql -X -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d profit_intelligence_phase2_test -c "ANALYZE"'
docker compose --profile data run --no-deps --rm -T -e POSTGRES_DB=profit_intelligence_phase2_test -e OPENAI_API_KEY= --entrypoint python data -m pytest -q -p no:cacheprovider --tb=short
docker compose build frontend
docker compose up --no-deps -d --wait frontend
docker compose exec -T frontend npm test
docker compose exec -T frontend npm run typecheck
docker compose exec -T frontend npm run build
docker run --rm -i --network container:autonomous-profit-intelligence-frontend-1 --user "$(id -u):$(id -g)" -e HOME=/tmp --mount "type=bind,source=$PWD/docs/screenshots,target=/shots" mcr.microsoft.com/playwright:v1.58.2-noble sh -ec 'cd /tmp && npm install --no-audit --no-fund playwright@1.58.2 && cat > browser.cjs && node browser.cjs' < .phase7b/browser.cjs
docker stop phase7b-confirmation-backend
```

The second generator invocation used the same confirmation command against the already-frozen database and verified matching rows. The exact-verification replay used `docker exec -i phase7b-confirmation-backend python -c` with the capture on stdin and the normal local batch endpoint. The original baseline and isolation checks used `docker compose exec -T backend python -`, and role grants were checked through `docker compose exec -T db sh -ec 'psql -X -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"'`. Local run outputs and the browser driver remain under ignored `.phase7b/`.

The Git index is empty. Work remains in the working tree, with no staged files, commits, push, publication, or visibility change.
