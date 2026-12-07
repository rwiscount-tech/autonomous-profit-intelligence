# Phase 7 validation

## Evaluation architecture and frozen artifacts

The evaluation follows the [financial evaluation methodology](evaluation-methodology.md). Seed `700031` produced **3,210 facts**, 18 stores, 12 vendors, and 96 products over the two-year challenge. It includes **30 genuine, 30 benign, and 6 ambiguous cases**. The generator froze the labels before the first runtime execution. Three isolated databases reproduced the same source and manifest hashes.

- Business fingerprint `cd4ec24af7f29a82ee639bdabf29b6f2ff002028f57ed79ecbcd4c21d1558803`
- Frozen manifest SHA-256 `4369d7ab2c7354920d7f81d945e238ae56efb9ad1fcaf28ae20671e4db7343c9`
- Case-level scores outside runtime [pre-fix](evaluation/phase7-pre-fix.json), [payment fix](evaluation/phase7-payment-fix.json), [both financial fixes](evaluation/phase7-final.json)

The historical demonstration fingerprint is `b69545e60b7db249fccd523f74fa5c65161b08c9201023774bcd3ed5d760ff85`. The historical alternate seed is `55be0e488b5114fdc67f252a93fb57cc07c453adeac4e0be66ca3b096169168d`. Each historical dataset yielded 30 TP, 0 FP, 30 TN, and 0 FN for supported discovery and accepted verification. Precision, recall, and F1 were 1.00. Their labeled event amounts were exact under the Phase 3 and Phase 5 methodology. The datasets use the same historical generator and have been previously scored and inspected.

## Challenge findings and corrective changes

| Stage | TP | FP | TN | FN | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Screening, final | 30 | 25 | 5 | 0 | 54.55% | 100% | 70.59% |
| Supported discovery, pre-fix | 30 | 0 | 30 | 0 | 100% | 100% | 100% |
| Verification, pre-fix | 27 | 0 | 30 | 3 | 100% | 90% | 94.74% |
| Verification, payment fix | 27 | 0 | 30 | 3 | 100% | 90% | 94.74% |
| Supported discovery, both fixes | 30 | 0 | 30 | 0 | 100% | 100% | 100% |
| Verification, both fixes | 30 | 0 | 30 | 0 | 100% | 100% | 100% |

Screening indicators include benign cases under review. Final verification had 10 TP, 0 FP, 10 TN, and 0 FN in each domain. Root-cause and financial classification agreement were 30/30 detected genuine events. Expense MAE was $90.22. Procurement and margin MAE were $0.00. Overall MAE was **$30.07**, maximum absolute classified error was **$565.60**, and total absolute error was **$902.20 / $40,667.34**, or **2.22%**. Exact dollar reconstruction against frozen labels was 28/30 events. The two expenses combine an existing recurring-service credit with a new credit and split settlement. The frozen cash labels omit the original credit in the planted payment attribution and exceed recorded cash on the affected invoice by $336.60 and $565.60. The labels and measured discrepancies remain intact. A separate reserved seed was not scored, so the post-fix result measures this inspected suite.

Two ambiguous expense cases initially became unsupported $1 cash verifications. The read path now requires the sum of a payment's allocations across invoices to fit within the recorded payment. After this fix the six ambiguous cases all received insufficient-evidence discovery dispositions and none contributed to verified totals. The original verification misses affected three procurement events and four invoice findings. Screening had passed only selected line rows into invoice classification. Discovery now reloads the complete scoped obligation for multi-line invoices, with the same bounded reload used by verification. Incomplete line scope remains qualified. After the second fix, verification recovered all three labeled events.

All **32/32 accepted findings** traced to PostgreSQL evidence. There were zero unsupported or unadjudicated verified findings and zero duplicate eligible economic keys. There were **32 unique eligible exposures** and **$0.00 portfolio aggregation error**. Final classified totals were **$5,094.35 historical cash**, **$6,657.55 outstanding payment**, and **$28,013.24 observed policy variance**. Controlled application tests also place both sides of ambiguous overlaps outside counted totals. Repeated deterministic investigations retained separate records and shared the existing opportunity without increasing totals.

## Comparative investigation evaluation

| Objective | Completion | MCP calls / model requests | Findings in objective domain / total | Supporting / contradictory finding counts | Supported labeled events in objective domain | Elapsed |
|---|---|---:|---:|---:|---:|---:|
| Expense | Completed | 4 / 0 | 10 / 10 | 6 / 10 | 6 | 3.79 s |
| Procurement | Completed | 4 / 0 | 6 / 6 | 6 / 6 | 6 | 4.22 s |
| Margin | Completed | 8 / 0 | 6 / 10 | 10 / 6 | 2 | 5.59 s |

These objective-aware runs use bounded analytical pages. The margin run included procurement follow-up for the recorded cost bridge. Their supported-event counts are coverage observations rather than an exhaustive recall comparison. Each run preserved scope limitations. All three matched report findings and calculations to linked persisted MCP envelopes with zero unsupported structured claims. Persisted SSE replay after a midpoint cursor matched 13, 13, and 23 events in the respective streams. Historical live observations remain **10.04 s**, **9.64 s**, and **13.56 s** in Phases 4C and 5B. Phase 7 made no additional live requests.

## Local performance and reproducibility

Operations used the running local challenge API. Overview, portfolio, and baseline each had a warm-up before their measured series. Reconciliation is time within its transaction after acquiring the relevant lock. Investigation measurements include the client waiting for the terminal SSE event and fetching the report. Small samples are reported as ranges and medians.

| Operation | n | Minimum ms | Median ms | Maximum ms |
|---|---:|---:|---:|---:|
| Executive overview | 10 | 9.29 | 9.90 | 13.23 |
| Portfolio | 10 | 9.96 | 11.55 | 15.14 |
| Deterministic baseline | 3 | 310.47 | 332.16 | 567.26 |
| Deterministic flagship | 3 | 2,907.28 | 3,797.12 | 5,910.31 |
| Expense investigation | 1 | 4,259.91 | 4,259.91 | 4,259.91 |
| Procurement investigation | 1 | 4,612.77 | 4,612.77 | 4,612.77 |
| Individual verification | 8 | 13.68 | 20.97 | 97.62 |
| Batch verification, at most 20 | 7 | 210.14 | 484.45 | 560.25 |
| Reconciliation | 32 | 1.31 | 2.19 | 4.83 |
| Scenario | 5 | 7.42 | 9.41 | 53.70 |
| Proposal creation | 5 | 9.57 | 10.56 | 14.76 |
| Approval | 5 | 11.84 | 12.96 | 69.92 |
| Simulation | 5 | 12.79 | 14.60 | 71.25 |

Three normalized baselines matched exactly after excluding execution identifiers and timings, and eight repeated verification requests returned the same stored records. The manifest and business fingerprint matched across the pre-fix and post-fix preparations. Timing samples were collected before the dependency patch, and the patched runtime was exercised separately through the full regression suite and browser checks. These are local API observations, with no sustained latency or capacity claim.

The nearest-rank P95 for the 32 reconciliation measurements was **4.62 ms**. P95 is omitted for the smaller samples.

## Security, approval, and reliability

| Severity | Component | Finding and disposition |
|---|---|---|
| High financial integrity | Payment attribution | Two ambiguous cash claims reached verified status in the pre-fix challenge. Validating whole-payment allocation sums removed both. Source permissions were unchanged. |
| Medium financial completeness | Procurement discovery | Candidate construction omitted invoice lines that did not independently trigger the screen. Reloading the selected obligation repaired the four finding-level rejections across three cases. |
| High scanner-reported dependency findings | Backend image | Docker Scout reported four high-severity MCP findings against 1.26.0 and three against the base image OpenSSL 3.5.9 packages. MCP is now 1.30.0, and the build upgrades OpenSSL and libssl from the Debian security repository. The rebuilt backend scan reported 0 critical and 0 high findings under the same severity filter. This was a package inventory scan. |
| Known deployment limitation | Approval identity and networking | Approval records use the local demonstration actor. Published services bind to loopback. Deployment with enterprise identity, production authorization, and stronger network controls is outside this checkpoint. |

The npm production and full audits each reported zero advisories for the checked frontend lockfile. Python `pip check` reported no broken requirements. Docker Scout scanned the backend only and filtered to critical and high severity. The scanner's output does not establish production security.

Actual PostgreSQL tests exercised permissions with application and MCP role connections. Source writes failed, while the application could insert verification records. Neither role was a superuser or could rewrite approval events. Runtime checks covered credential-free API responses, loaded frontend bundles, application logs, and missing evaluator and manifest mounts. MCP receives an explicit PostgreSQL reader environment through scoped stdio. The synthetic invoice marker and mocked supplier note verified that free-form text and nonnumeric content do not enter the model evidence projection. Existing SDK and typed-tool tests exercise schema validation, invalid scope, and evidence integrity. Controlled provider and MCP tests observe application behavior only. The application honors the existing 120-second live budget.

The isolated benchmark created five modeled proposals and attempted simulation before approval on each. All five were blocked. It exercised duplicate approval, confirmed approval, and simulation with null realized benefit. A concurrent test returned one approval and persisted one simulation for two confirmed requests. Existing transition tests covered rejection, version renewal, invalid scenario classifications, exact verification replay, and overlap exclusion. No execution wrote to enterprise source tables.

Mocked recovery tests covered provider timeout, MCP timeout, malformed tool response, transport failure, cancellation, and decision-budget exhaustion. The PostgreSQL unavailable test used an unreachable port. Actual SSE replay checks used midpoint cursors on completed reports. In the isolated container restart check, a controlled in-flight record became failed with `backend_restart`, while an existing completed report retained 10 findings and eight tool invocations. In-flight work does not resume automatically. An active browser disconnect and reconnect during a live provider call was outside this regression.

## Frontend, regression, and original data

System & Evaluation now renders a typed aggregate artifact that identifies the frozen synthetic evaluation and distinguishes discovery and verification. It shows case counts, precision and recall, amount error, traceability, duplicate accounting, and measured local performance separately from readiness and earlier validation. [Updated System & Evaluation screenshot](screenshots/09-phase7-system-evaluation.png).

The patched Chromium application passed the six-route executive path, from the overview through audit, actual deterministic investigation, evidence inspection, independent verification, a negative scenario, explicit approval, simulation, and reload. The investigation used eight MCP calls and zero model requests. The rendered evaluation figures matched the aggregate artifact. The browser recorded zero console errors or unexpected failed requests. The persisted browser trace was investigation `62a180d8-afce-43db-9a74-e2add0a5bc9e`, proposal `5d4d215d-4e7e-4948-8faa-6254407d01b6`, and simulation `051196a8-d8d7-472c-8169-79e8e242e402`.

All **67 backend tests** and **19 frontend tests** passed. TypeScript and the production build passed. The main production script was 300.58 kB, the lazy chart was 355.27 kB, and CSS was 20.01 kB before compression. The original 426,631-fact demonstration dataset and PostgreSQL volume were preserved. The final baseline retained its original fingerprint, 32 supported candidates, and all classified totals, with a complete semantic match after excluding execution identity and elapsed times.

## Reproduction and files

The new work is isolated in `backend/synthetic/challenge.py`, `backend/evaluation/{capture,challenge,public_summary}.py`, case artifacts in `docs/evaluation/`, and the linked methodology. Financial fixes touch the shared analytics data query, procurement classification, and portfolio reconstruction. Security dependency updates are in the backend Dockerfile and requirements. Coverage was added in `backend/tests/test_phase7_reliability.py`, `test_portfolio.py`, and `frontend/src/system-page.test.tsx`. The frontend System & Evaluation view imports only `frontend/src/phase7-summary.json`. Temporary execution traces live under ignored `.phase7/`.

Commands used the existing Compose project. The database provisioning instruction below was executed separately for `profit_intelligence_phase7_challenge`, `profit_intelligence_phase7_postfix`, and `profit_intelligence_phase7_final`. Each database used the same frozen source generation. Earlier captures used the application build at that stage. Rerun stateful capture against a clean named challenge database because it creates local application-state records.

```bash
docker compose exec -T db sh -ec 'psql -X -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"' <<'SQL'
SELECT 'CREATE DATABASE profit_intelligence_phase7_final' WHERE NOT EXISTS (
 SELECT FROM pg_database WHERE datname='profit_intelligence_phase7_final'
) \gexec
SQL
docker compose exec -T db sh /docker-entrypoint-initdb.d/10-enterprise-roles.sh profit_intelligence_phase7_final
docker compose --profile data build data
docker compose --profile data run --no-deps --rm -T -e POSTGRES_DB=profit_intelligence_phase7_final data migrate
docker compose --profile data run --no-deps --rm -T -e POSTGRES_DB=profit_intelligence_phase7_final --entrypoint python data -m synthetic.challenge
docker compose build backend
docker compose run --no-deps -d --name phase7-final-backend -e OPENAI_API_KEY= -e POSTGRES_DB=profit_intelligence_phase7_final backend
docker exec -i phase7-final-backend python - < backend/evaluation/capture.py > .phase7/capture-final.json
docker build --target evaluator -f backend/Dockerfile -t autonomous-profit-intelligence-evaluator .
docker run --rm -i --network none -v autonomous-profit-intelligence_evaluation-manifests:/evaluation:ro --entrypoint python autonomous-profit-intelligence-evaluator -m evaluation.challenge < .phase7/capture-final.json > docs/evaluation/phase7-final.json
docker run --rm -i --network none --entrypoint python autonomous-profit-intelligence-evaluator -c "$(cat backend/evaluation/public_summary.py)" < .phase7/challenge-final.json > frontend/src/phase7-summary.json
docker compose --profile data run --no-deps --rm -T data validate > .phase7/demo-dataset.json
docker compose --profile data run --build --no-deps --rm -T -e POSTGRES_DB=profit_intelligence_phase2_test -e OPENAI_API_KEY= --entrypoint python data -m pytest -q -p no:cacheprovider --tb=short
docker compose build frontend
OPENAI_API_KEY= docker compose up --no-deps -d --wait backend frontend
docker compose exec -T frontend npm test
docker compose exec -T frontend npm run typecheck
docker compose exec -T frontend npm run build
docker compose exec -T frontend npm audit --omit=dev --json
docker compose exec -T frontend npm audit --json
docker exec phase7-postfix-backend python -m pip check
docker scout cves local://autonomous-profit-intelligence-backend:latest --only-severity critical,high
docker run --rm --user root --entrypoint sh autonomous-profit-intelligence-backend:latest -ec 'apt-get update -qq && apt-cache policy openssl libssl3t64'
docker exec -i phase7-final-backend python - < .phase7/restart-check.py > .phase7/interrupted-id
docker restart phase7-final-backend
docker run --rm -i --network container:autonomous-profit-intelligence-frontend-1 --user "$(id -u):$(id -g)" -e HOME=/tmp --mount "type=bind,source=$PWD/.phase7/screenshots,target=/shots" mcr.microsoft.com/playwright:v1.58.2-noble sh -ec 'cd /tmp && npm install --no-audit --no-fund playwright@1.58.2 && cat > browser.cjs && node browser.cjs' < .phase7/browser.cjs
docker compose up --no-deps -d --wait backend
docker stop phase7-challenge-backend phase7-postfix-backend phase7-final-backend
```

The pre-fix and payment-fix commands used the respective container, database, and capture filenames. The final production baseline and secret checks used `docker compose exec -T backend python -` with localhost-only scripts. Database grants used `psql` and `has_table_privilege` from the DB container, and external access was checked with `docker compose port backend 8080` and `docker compose port frontend 8080`.

## Remaining limits

The primary numerical targets were met on the frozen challenge after the fixes. Exact event-level dollar agreement remained 28 of 30. The suite has no independent final confirmation seed and cannot establish real-world audit accuracy. Runtime verification independently reloads source inputs while sharing deterministic calculations with discovery. The historical live evidence remains the only paid-inference evidence. Repository status remained an empty index with the project files untracked. Nothing was staged, committed, pushed, or published.

## Phase 7B closeout

The [Phase 7B validation report](phase-7b-validation.md) independently reconciles both historical expense-label discrepancies and reports the first pass on a separately frozen confirmation seed. The Phase 7 results above remain the historical record.
