# Phase 5 validation

## Verification and reconciliation

The `app.portfolio` layer accepts a persisted investigation finding or a baseline candidate plus dataset fingerprint. It reads operational records in a read-only transaction, then writes the verification and reconciles eligible exposures in a separate application-state transaction. The result preserves the original candidate, reconstruction, signed amount differences by classification, source citations on both sides, business rules, limitations, and decision. The synchronous API completes the verification in the request. Unsubmitted candidates are pending only in the discovery workflow. Fingerprint mismatch supersedes a result for the active portfolio.

Inputs come from fresh, scoped source queries. The verifier validates evidence identity and relevance, reporting windows, entities, economic keys, and the set of financial classifications. It uses Decimal and the existing cent rounding and rejects a classified difference exceeding one cent. Exact reconstruction was observed in all accepted evaluation findings. This verifies the evidence independently of the discovery result. Both paths share low-level financial arithmetic and domain rules, so a common implementation error could affect both.

- Expense reconstruction checks invoice, line, purchase, credit, payment, and allocation context. Excess recorded settlements, unpaid duplicate obligations, recurring charges, and installments have distinct treatment.
- Procurement reconstruction uses effective contract and price terms, order quantities, discounts, authorized exceptions, credits, and actual allocations. Gross excess and paid or unpaid net excess serve different purposes. Recovery requires a separate assumption.
- Margin reconstruction uses booked sale and promotion records, refund and recognized cost inputs, and variable fulfillment costs. Observed policy variance keeps its own classification. The aggregate adverse gross COGS bridge and discount counterfactuals require further evidence before a savings estimate is supportable.

Opportunity IDs hash the active fingerprint, sorted economic exposure keys, and classified amounts. Existing economic keys refer to the relevant source lines, allocations, or sales events. Exact matches reuse one opportunity and preserve each verification and investigation link. Shared keys with different amounts, classifications, or a partly shared key set place both opportunities into overlap review and exclude both from totals. Reconciliation serializes writes per fingerprint. Review resolves ambiguity outside the current automation, and historical investigations remain available.

Priority is a three-level rule. Positive outstanding exposure ranks first, recorded historical loss second, and policy variance third. Amount breaks ties. The portfolio exposes the verification outcome and assigned business function for triage. Portfolio filters cover domain, classification, minimum amount, state, priority, outcome, and responsible function. Recovery, savings, and costs are unavailable until there are suitable assumptions. The priority rule expresses operational actionability and does not estimate recovery probability.

## Remediation and permissions

The Phase 3 financial calculator uses explicit scenario assumptions, with zero, negative, unavailable, and nonrecurring outcomes carried through. The deterministic proposal records a source-backed corrective action and the current version of its financial assumptions. Drafts can be submitted or cancelled. Pending proposals can be approved, rejected, returned for changes, or cancelled. Revised proposals return to draft with a new version and require renewed approval. Approval and simulation require explicit confirmation. The service checks expected versions and transitions under row locks, preserving an append-only history with a local demonstration actor. The actor is suitable for the local demonstration. Enterprise identity and delegated authorization are outside the implementation.

The simulation stores a separate local record with the approved proposal and modeled outcome, if supplied. Retrying the same request returns the existing simulation. A second proposal cannot register another simulation for the same opportunity. Observed classified exposure, modeled benefit, approved assumptions, and simulated results remain separate. Actual realized benefit remains unavailable because the demonstration has no external execution or outcome feed.

Migration `0006` introduces verification, opportunity, proposal, approval, and simulation tables in the investigation schema. `profit_app` receives select and insert on verification, approval, and simulation, and select, insert, and update on opportunities and proposals. The enterprise source write boundary and read-only MCP role were checked after migration. The application runtime image excludes evaluation code and the ground-truth mount. The dedicated scorer mounts ground truth read-only with networking disabled. The credential-free workflow and runtime isolation checks passed. The local audit history relies on application and database controls.

## Measured results

| Demo classified amount | USD |
|---|---:|
| Historical cash exposure | 7,203.25 |
| Preventable outstanding payment exposure | 16,177.84 |
| Observed policy variance | 45,845.34 |

The baseline produced 32 supported findings, yielding 32 eligible unique exposures. Ten were verified and 22 verified with limitations. The comparison batch challenged the verifier with all 72 legitimate baseline findings represented as supported candidates. All 72 were rejected. A separate tampered-amount case was rejected with original and reconstructed amounts preserved.

| Representative opportunity | Source and reconstruction |
|---|---|
| Expense duplicate settlement | Invoice `IN-AAF9656658128` (`a5946343-5f22-49f3-9c7f-977b6488de7e`). $7,384.00 allocated cash less $3,692.00 net payable yields $3,692.00 historical exposure. |
| Procurement price compliance | Invoice `IN-2C6B2E929401D` (`a3b145e9-7df8-4a68-8733-5cf42c739739`), line `be0617f3-2dcb-4038-a41b-ad70d86667d1`. $617.58 gross contractual excess less $154.40 credits yields $463.18 in paid excess. |
| Margin promotion discount | Sale `2ad9239a-b82e-4813-be3f-31670c74ac58` anchors one promotion cohort with $17,520.24 observed policy variance. Source sale includes $5,055.30 gross, $4,145.51 discount, $2,949.13 gross COGS, and $123.00 fulfillment costs. The cohort figure covers more than this one sale. |

### Flagship procurement trace

Deterministic investigations `20deaa41-eb33-40b1-96d1-1cf80b079872` and `8cb6f2a9-8157-4045-9264-c89eca8ae0fc` independently discovered the procurement event above with zero model requests. Verification reloaded the contract and settlement, considered the $154.40 credit, and joined both findings to baseline opportunity `fb88e13d0415dfadff3a295e0252280ff3c3b15846c374540b406bee1f627fd3`. The opportunity count and each classified total stayed unchanged.

A base scenario assumed 35% recovery, zero future realization, $25.00 implementation, $12.00 annual operating cost, a one-month delay, and recovery in month three. It modeled $162.11 one-time recovery, $11.00 first-year operating costs, and $126.11 first-year net benefit with payback in month three. Proposal `5be62c9d-4bae-4f40-a289-d4d526a936f0` progressed from draft to pending approval to approved to simulated after a deliberate local action. The pre-approval simulation returned HTTP 409. Repeated execution returned simulation `18426767-e23f-4af8-8d62-4ddf87d8b5da` with a single history record and null realized benefit. A second proposal, `a605b58e-f6fc-46af-9c5b-0312c4071780`, was rejected and its simulation returned HTTP 409.

### Evaluation and timing

The demo and independent holdout each have 30 labeled genuine events and 30 benign cases. The isolated scorer matched all 30 genuine events and no false positives or false negatives on each dataset after verification. This gives labeled-event precision and recall of 100% and false-positive and false-negative rates of 0% on each synthetic set. Each accepted set had 32 findings with exact classified amounts across 30 events, 32 unique persisted exposures, and 186 supporting or contradictory citations. The demo submitted explicit benign challenges in addition to supported candidates. The holdout verified only discovered supported findings, so its benign-case score incorporates candidate selection and does not measure explicit verifier rejection of every holdout benign case. Shared arithmetic and synthetic coverage limit the inference. Existing discovery results and verification results can be compared using the same isolated manifest; no manifest was used in runtime reconstruction.

| Local API measurement | Time |
|---|---:|
| Individual verification with reconciliation | 65.47 ms |
| Initial 32-candidate batch | 2,133.37 ms |
| Repeated 32-candidate batch | 2,138.22 ms |
| Initial portfolio retrieval | 45.32 ms |
| Portfolio retrieval before and after repeated investigations | 51.35 / 69.94 ms |
| Scenario | 58.34 ms |
| Proposal creation | 64.08 ms |
| Approval | 46.35 ms |
| Simulation | 45.44 ms |

These are observed local request timings. Reconciliation runs within verification and has no separate timing measurement. The final baseline took 1,927.91 ms versus 1,529.16 ms in the initial sample. All financial and source findings matched, with differences limited to execution identity and timings. Two earlier live runs reported decision-step exhaustion, so stable reproduction of the accepted Phase 4C live latencies remains unverified. The deterministic workflow finished independently of provider behavior.

The demonstration dataset retained 426,631 fact records and fingerprint `b69545e60b7db249fccd523f74fa5c65161b08c9201023774bcd3ed5d760ff85`. The final validation used the existing PostgreSQL volume. The original annual net sales remained $2,000,152,352.92.

## Docker validation

Commands used for build, migration, test, and isolated verification scoring include the following. The dedicated test and holdout databases use the idempotent enterprise role bootstrap documented in the README.

```bash
docker compose config --quiet
docker compose --profile data run --build --rm -T data migrate
docker compose up --build --wait
docker compose --profile data run --rm -T -e POSTGRES_DB=profit_intelligence_phase2_test --entrypoint python data -m pytest -q -p no:cacheprovider
docker compose exec -T frontend npm test
docker compose exec -T frontend npm run build
docker compose --profile data run --rm -T data validate
docker build --target evaluator -f backend/Dockerfile -t autonomous-profit-intelligence-evaluator .
docker run --rm -i --network none -v autonomous-profit-intelligence_evaluation-manifests:/evaluation:ro --entrypoint python autonomous-profit-intelligence-evaluator -m evaluation.verification < .phase5/demo-verified.json > .phase5/demo-score.json
docker run --rm -i --network none -v autonomous-profit-intelligence_evaluation-manifests:/evaluation:ro --entrypoint python autonomous-profit-intelligence-evaluator -m evaluation.verification < .phase5/holdout-verified.json > .phase5/holdout-score.json
docker run --rm -i --network container:autonomous-profit-intelligence-frontend-1 mcr.microsoft.com/playwright:v1.58.2-noble sh -ec 'cd /tmp && npm install --no-audit --no-fund playwright@1.58.2 && cat > browser.cjs && node browser.cjs' < .phase5/browser.js > .phase5/browser.out 2>&1
```

The backend suite passed 53 tests with one existing warning. The frontend suite passed 12 tests, and the TypeScript check and production build passed. The PostgreSQL integration tests exercise source reconstruction, contradictory cases, monetary discrepancy, incorrect evidence, portfolio deduplication, and approval and simulation guards. Additional adversarial suites and independent formula validation remain outside the current coverage.

## API and implementation inventory

All routes below are under `/api/v1`.

| Resource | Operations |
|---|---|
| Verifications | `POST /verifications`, `POST /verifications/batch`, `GET /verifications`, `GET /verifications/{id}` |
| Opportunities | `GET /opportunities`, `GET /opportunities/{id}`, `POST /opportunities/{id}/scenario` |
| Remediation | `GET /remediations`, `POST /remediations`, `GET /remediations/{id}`, `POST /remediations/{id}/transition`, `POST /remediations/{id}/revise`, `POST /remediations/{id}/simulate` |

Verification detail contains original and recalculated evidence. Opportunity detail contains related identities and verification provenance. Proposal detail returns decision and simulation history. List endpoints have bounded pagination.

- Backend implementation lives in `backend/app/portfolio/`, registered in `backend/app/main.py`. Migration is `backend/alembic/versions/0006_portfolio.py`. Offline scoring is in `backend/evaluation/verification.py`. PostgreSQL coverage is in `backend/tests/test_portfolio.py`.
- Frontend implementation lives in `frontend/src/portfolio.tsx` and the existing navigation in `frontend/src/main.tsx`. UI coverage is in `frontend/src/portfolio.test.tsx`.
- The README links this report. The gitignore excludes local Phase 5 traces under `.phase5/`.

Numeric scenario modeling currently supports one-time recovery for historical cash exposure. Outstanding and margin opportunities support evidence review and an amount-free simulation. A supported recurrence model or prevention counterfactual would be required to project steady-state benefits. Pending candidates have no persisted queue or portfolio count before submission. Priority and evidence quality are presented as rule and verification outcome, with no separate calibrated scores. Conflicting exposure groups are visible and held out of totals, with no UI action for resolving them. The targeted test suite does not separately exercise every named cross-mode, comparator, and UI case in the request.

## Browser and repository status

At a 390 × 844 viewport, Chromium started a deterministic expense investigation, opened its completed report, selected a payment-allocation candidate from the Opportunity Portfolio, persisted verification, inspected the opportunity, calculated a scenario with 20% assumed recovery and explicit zero costs, and created a remediation proposal. The browser submitted and confirmed approval, confirmed simulation, and reloaded to verify that approval history and the simulation persisted. The response carried null actual realized benefit and the page displayed its unavailable status.

- Investigation `e8ee060e-f507-42ee-86db-5ec25c396c63`
- Verification `5109b96c-1b56-4ded-8cc5-cf005856d5c2`
- Proposal `3f2f374e-6811-4a82-8a3e-13e2c9d88435`
- Simulation `bf26fcf1-fa7a-4078-9325-b458469e688b`

Git has no initial commit and the index is empty. The existing project tree and Phase 5 deliverables are untracked. No repository publication or visibility changes were made.

## Phase 5B follow-up

Phase 5B added persisted pending status counts, conditional numerical models for outstanding payments and promotional policy variance, and a separate reconciliation timing. The [Phase 5B validation report](phase-5b-validation.md) records the revised behavior, regression evidence, and the live-run approval blocker. The results above describe the original Phase 5 checkpoint.
