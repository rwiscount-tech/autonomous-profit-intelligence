# Phase 3 implementation report

## Implementation

- Added `backend/app/analytics/` for typed requests and results, SQL data access, expense, procurement and margin detectors, evidence, exposure identity, Decimal financial scenarios, variance bridges, synchronous baseline, API, and command-line execution. Updated `backend/app/main.py` to register the API.
- Added Alembic revision `0004` with a narrowly granted fingerprint and reporting-period view and invoice and service lookup indexes. The application role retains read-only access to selected business data and the view. The investigation role remains read-only with the existing business table grants.
- Added `backend/evaluation/score.py`, its isolated Docker image target, and `backend/tests/test_analytics.py`. Updated the backend Dockerfile and ignore rules for generated analysis artifacts. The evaluator uses completed artifacts as input, a read-only volume, and networking disabled. The ordinary backend has no evaluation mount or code and lacks access to generation credentials or labels.
- Added `frontend/src/audit.tsx` and `frontend/src/audit.test.tsx`. Updated navigation in `frontend/src/main.tsx` and the enterprise styles in `frontend/src/styles.css`. Updated the README and added [financial and analytical methodology](analytical-baseline.md).

The baseline is synchronous and uses bounded SQL and Pydantic outputs, a read-only repeatable-read snapshot, and cent-precision Decimal calculations. It emits supporting and contradictory business-record evidence and stable exposure keys. Aggregates omit overlapping findings conservatively. The normal runtime still has three services. The baseline requires no external inference credentials.

| API | Live verification |
| --- | --- |
| GET /api/v1/analytics/capabilities | Returned all implemented capability groups |
| POST /api/v1/analytics/baseline/run | Full dataset and a separate annual margin scope succeeded. The latter honored a one-result-per-status cap. |
| POST /api/v1/analytics/comparison | Calendar 2023 and calendar 2024 bridges reconciled independently |
| POST /api/v1/analytics/impact/scenario | The explicit timing example returned $1,250 first-year modeled net benefit and month-five payback |

In the comparison, contribution fell by $45,683,087.38 with a $0.00 residual. Net recorded procurement expenditure increased by $35,620,589.52. The bridge included $43,643,453.04 in authorized rate effect, $2,851.44 in unexplained billed rate effect and a −$0.01 rounding residual. These are period bridges of recorded amounts.

## Actual baseline results

Both runs used the full 24-month period ending January 1, 2025, the standard USD 1 per-record materiality and default response bounds. The demo uses seed 482391 and 426,631 facts. The separate evaluation database uses seed 739251 and 426,230 facts.

| Dataset and domain | Signals | Supported candidates | Legitimate classifications | Insufficient | Evidence references | Domain time |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Demo expense | 18 | 10 | 8 | 0 | 94 | 204.445 ms |
| Demo procurement | 59 | 12 | 47 | 0 | 302 | 1,037.681 ms |
| Demo margin | 27 | 10 | 17 | 0 | 175 | 282.300 ms |
| Holdout expense | 18 | 10 | 8 | 0 | 94 | 184.437 ms |
| Holdout procurement | 50 | 12 | 38 | 0 | 252 | 1,021.051 ms |
| Holdout margin | 25 | 10 | 15 | 0 | 159 | 246.671 ms |

Both runs produced 32 supported findings. Each has 30 labeled case matches and two cases with multiple findings on different invoice obligations. The demo returned 104 signals and 72 legitimate dispositions. The holdout returned 93 signals and 61 legitimate dispositions. Valid installments, independent service scope or periods, authorized pricing and promotional terms, and approved special fulfillment rates supported legitimate dispositions. The full datasets returned zero insufficient-evidence dispositions. Independently built ambiguous invoice and peer-variance fixtures exercised that classification.

| Dataset and domain | Observed cash loss | Outstanding payment exposure | Observed policy variance |
| --- | ---: | ---: | ---: |
| Demo expense | $5,533.00 | $14,248.40 | — |
| Demo procurement | $1,670.25 | $1,929.44 | — |
| Demo margin | — | — | $45,845.34 |
| **Demo total by classification** | **$7,203.25** | **$16,177.84** | **$45,845.34** |
| Holdout expense | $5,800.00 | $16,191.00 | — |
| Holdout procurement | $1,439.74 | $2,806.48 | — |
| Holdout margin | — | — | $31,714.61 |
| **Holdout total by classification** | **$7,239.74** | **$18,997.48** | **$31,714.61** |

No dataset-specific opportunity forecast was populated because the baseline lacks verified recovery rates, implementation commitments, future eligible volumes, and demand response. The standalone scenario check used a hypothetical $2,000 eligible loss, a 75% recovery rate, $250 implementation cost, two months of implementation delay, and month-five recovery. The modeled first-year result was $2,000 × 75% − $250 = $1,250. Recovery is modeled separately from the observed loss that provides its basis.

### Representative demo evidence

1. **Expense — observed historical cash loss of $3,692.00.** Invoice `a5946343-5f22-49f3-9c7f-977b6488de7e` had a $3,692.00 net payable. Allocations `0269a182-b40c-4a78-82bb-24986f59973f` and `a902feca-b468-4c62-b178-3b1637bedaf3` applied $3,692.00 each. The difference between $7,384.00 cash and the $3,692.00 payable was $3,692.00.
2. **Procurement — outstanding invoice exposure of $370.00.** Invoice `d99eeded-dd3b-45e1-93f3-062eae583442` had no cash allocated. Line `a15181b5-3c0d-4e9a-882a-69ce2bb855b8` billed 200 units at $46.37. Term `ed0dd9ba-6aad-41d3-ab50-84b56615a3d8` authorized $44.52 starting at 200 units. `200 × ($46.37 − $44.52)` yields $370.00 outstanding.
3. **Margin — observed fixed-unit policy variance of $3,333.36.** Promotion `6f93b7bd-2a1a-4df1-bc19-120ecbabeb64` approved $16.44 per unit and prohibited stacking. The actual booked stack on sales `e82ef1e7-d7ec-418f-b66b-9588cee9c2e3`, `c4ebbb5e-5d38-4253-85a4-f63c58477998`, and `020d2071-4c5d-4ce3-a3aa-f761643abe03` was $1,462.00, $979.54, and $891.82. Their sum is the policy variance on actual units. Customer behavior under another price remains unknown.

## Labeled evaluation

| Dataset and stage | TP | FP | FN | TN | Precision | Recall | False-positive rate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Demo screening | 30 | 26 | 0 | 4 | 53.57% | 100% | 86.67% |
| Demo supported classification | 30 | 0 | 0 | 30 | 100% | 100% | 0% |
| Holdout screening | 30 | 25 | 0 | 5 | 54.55% | 100% | 83.33% |
| Holdout supported classification | 30 | 0 | 0 | 30 | 100% | 100% | 0% |

Each supported-classification category matched 10 genuine cases and supported zero benign comparisons in either dataset. Screening included 8 expense, 10 procurement, and 8 margin benign cases on the demo, and 8, 10, and 7 respectively on the holdout. These cases were explicitly cleared by the classification stage. Benign service-overlap examples and several benign margin comparisons never triggered a retained signal. Those absences count as labeled true negatives and are separate from affirmative legitimate determinations.

On both datasets, coarse root mechanism agreement was 30/30, evidence completeness by the harness definition was 30/30, and mean absolute dollar error by case and classification was $0.00. Exact duplicate candidate rate was 0%. Two genuine cases per dataset matched multiple findings on distinct economic events. The scorer found zero ambiguous matches. It reported 44 unmatched non-supported findings in the demo and 34 in the holdout, with zero unmatched supported candidates. Unmatched findings fall outside labeled precision and recall.

These metrics cover a bounded synthetic population with structured approvals and known accounting patterns. The independently seeded holdout uses the same generator and remains a test of seed portability within that schema. Screening misses or unmodeled business explanations can occur with incomplete data. The rules use documented business logic and the operational schema. The initial demo smoke run checked query execution and performance before scoring. Thresholds and detector logic were frozen before holdout scoring.

## Runtime and verification

| Measurement | Demo | Holdout |
| --- | ---: | ---: |
| Baseline elapsed time | 1,527.934 ms | 1,455.222 ms |
| Isolated evaluation elapsed time | 10.112 ms | 8.841 ms |
| Analysis artifact | 432,353 bytes | 384,393 bytes |

Ten sequential localhost baseline POST requests after two warm-ups all returned HTTP 200. Latency ranged from 1,376.832 to 1,695.350 ms, with a 1,445.137 ms median and 1,695.350 ms nearest-rank p95. Each sampled response returned 432,353 bytes. The small sample and local Docker Desktop setup limit extrapolation.

The demo replay reproduced all financial, disposition, and evidence fields after excluding execution identifiers and timings. A separate post-run reconciliation took 40.67 seconds and revalidated the original 426,631 demo facts and fingerprint. The original demo business fingerprint is `b69545e60b7db249fccd523f74fa5c65161b08c9201023774bcd3ed5d760ff85`. The independent holdout fingerprint is `55be0e488b5114fdc67f252a93fb57cc07c453adeac4e0be66ca3b096169168d`.

- **42 backend tests passed**, including all 24 from Phases 1 and 2. Starlette emitted the existing HTTPX test-client deprecation warning.
- **8 frontend tests passed.** TypeScript and Vite production build passed. The bundle contained 246.52 kB of JavaScript and 8.10 kB of CSS before gzip.
- Chromium ran the live baseline at mobile width, verified all result counts, filtered candidates, inspected an actual source-evidence record, and reached the existing system health view.
- All three services are healthy. Liveness, readiness, system metadata and the existing enterprise overview succeeded. Alembic reports `0004 (head)`.
- PostgreSQL confirmed the app is a non-superuser and lacks source and analytical-view writes or access to raw dataset metadata. The analytical transaction reported read-only mode. Existing permission tests verified the restricted investigation role. The runtime had zero mounts, no generator or evaluator packages, and no OpenAI API or elevated role credentials. The manifest URL returned HTTP 404.

## Docker commands

The Windows Docker CLI ran from WSL. The test and holdout databases reuse the project Postgres service. The holdout database was provisioned separately and seeded before its analytics run.

```bash
docker.exe compose exec -T db sh -ec 'psql -X -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"' <<'SQL'
SELECT 'CREATE DATABASE profit_intelligence_phase3_holdout' WHERE NOT EXISTS (
  SELECT FROM pg_database WHERE datname = 'profit_intelligence_phase3_holdout'
) \gexec
SQL
docker.exe compose exec -T db sh /docker-entrypoint-initdb.d/10-enterprise-roles.sh profit_intelligence_phase3_holdout
docker.exe compose --profile data run --rm -T -e POSTGRES_DB=profit_intelligence_phase3_holdout data migrate
docker.exe compose --profile data run --rm -T -e POSTGRES_DB=profit_intelligence_phase3_holdout data generate --profile evaluation --seed 739251 --start 2023-01-01 --months 24
docker.exe compose --profile data build data backend
docker.exe compose --profile data run --rm -T data migrate
docker.exe compose --profile data run --rm -T -e POSTGRES_DB=profit_intelligence_phase3_holdout data migrate
docker.exe compose up --wait backend
docker.exe compose --profile data build data
docker.exe compose --profile data run --rm -T -e POSTGRES_DB=profit_intelligence_phase2_test data migrate
docker.exe compose --profile data run --rm -T -e POSTGRES_DB=profit_intelligence_phase2_test --entrypoint python data -m pytest -q -p no:cacheprovider --tb=short
docker.exe compose config --quiet
docker.exe compose up --build --wait
docker.exe compose exec -T frontend npm test
docker.exe compose exec -T frontend npm run build
docker.exe build -f backend/Dockerfile --target evaluator -t autonomous-profit-intelligence-evaluator .
docker.exe compose exec -T backend python -m app.analytics.cli </dev/null > .phase3/demo.json
docker.exe compose exec -T backend python -m app.analytics.cli </dev/null > .phase3/demo-repeat.json
docker.exe compose run --rm -T -e POSTGRES_DB=profit_intelligence_phase3_holdout --entrypoint python backend -m app.analytics.cli </dev/null > .phase3/holdout.json
docker.exe run --rm -i --network none --mount type=volume,src=autonomous-profit-intelligence_evaluation-manifests,dst=/evaluation,readonly autonomous-profit-intelligence-evaluator < .phase3/demo.json > .phase3/demo-score.json
docker.exe run --rm -i --network none --mount type=volume,src=autonomous-profit-intelligence_evaluation-manifests,dst=/evaluation,readonly autonomous-profit-intelligence-evaluator < .phase3/holdout.json > .phase3/holdout-score.json
docker.exe compose --profile data run --rm -T data validate > .phase3/preserved-demo.json
docker.exe compose --profile data run --rm -T --entrypoint alembic data current
docker.exe compose ps
docker.exe inspect --format '{{len .Mounts}} mounts' autonomous-profit-intelligence-backend-1
```

The live role and transaction checks ran via `docker.exe compose exec -T backend python -` with a SQLAlchemy verification script on standard input. The browser ran with a Playwright smoke script on standard input:

```bash
docker.exe run --rm -i --network container:autonomous-profit-intelligence-frontend-1 -w /tmp/browser-check mcr.microsoft.com/playwright:v1.58.2-noble sh -ec 'npm install --no-save --no-package-lock playwright@1.58.2 >&2; exec node -'
```

## Limitations, deviations, and Git

No architectural deviations were required. Source scopes are bounded and the schema provides contracts, allocations, approvals and aggregate sales for selected business rules. Gross purchase price variance measures representative recorded purchasing. Expense scope relies on recorded service identifiers and date windows. Approved service costs or discounts can still need broader business review. The scenarios remain contingent on the supplied assumptions and the candidate lifecycle is pending independent verification. Phase 3 tests reuse the existing dedicated test database. The independently seeded holdout retains its own database. No Phase 3 acceptance criterion remains outstanding.

The project remains on `main` with an empty index, no commits, and no remotes. The 77 project files are untracked. Nothing was staged, committed, pushed, or published.
