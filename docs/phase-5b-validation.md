# Phase 5B validation

## Candidate status and exposure reconciliation

The portfolio API now derives a candidate status from persisted investigation reports and verification history. An investigation candidate is keyed by investigation ID plus finding ID. The dataset fingerprint sets the scope of the evidence. Within an active-dataset report, only supported candidate findings qualify. A report candidate without a verification is pending. A candidate with verification history takes its latest recorded outcome, ordered by creation timestamp and verification ID. Older-dataset candidates count as superseded. Repeated exact verification requests return the existing result. Several distinct attempts for the same candidate contribute one current status while retaining their audit records.

Baseline candidates are generated on demand. Loading a baseline does not create pending records. Submitting one for verification persists it, and its latest result contributes one completed candidate keyed by fingerprint and finding ID. The application returns all six status counters, including zeros, in `GET /api/v1/opportunities` under `outcomes`. The Opportunities page labels the pending count as persisted candidates awaiting verification. Counts describe candidates and remain separate from unique financial exposures. No schema migration or role changes were needed.

A Chromium run against the demonstration database created deterministic investigation `d8a796e3-55b8-4ee9-a8cd-0be806839da4` and discovered five supported candidates. Pending moved from **215 → 220 → 219 → 215** after report completion, one browser verification, and a four-candidate batch. Completed totals finished at 10 verified, 30 verified with limitations, 73 rejected, zero insufficient-evidence, and zero superseded. These are snapshot counts across existing reports and submitted baseline candidates. The **32** eligible unique exposures and classified exposure amounts remained **$7,203.25 historical**, **$16,177.84 outstanding**, and **$45,845.34 observed policy variance**.

PostgreSQL integration coverage verified the same economic event from the baseline, an actual deterministic investigation, and a controlled persisted live-mode report. The three records retained their provenance while sharing an opportunity ID and one contribution to portfolio totals. The controlled report exercises cross-mode reconciliation without paid inference. A separate controlled check covers persisted partial overlap and bilateral exclusion from totals.

## Conditional financial modeling

The existing `POST /api/v1/opportunities/{id}/scenario` accepts the historical scenario shape and two additional shapes. Each new shape requires a scenario name, implementation cost, additional costs over the selected horizon, and a reporting horizon of 1–120 months. All inputs are explicit, including zero values. The API rejects amounts, rates, or horizons outside their schema and rejects scenario types without positive verified exposure in the relevant classification.

- **Payment prevention** uses `kind: payment_prevention`, `preventable_rate`, and `acknowledge_contingent_eligibility: true`. Gross payment prevention equals verified outstanding exposure times the assumed preventable proportion, capped by the 0–1 rate. Net cash benefit equals gross prevention less implementation and additional horizon costs. The acknowledgment covers legal and operational eligibility within the horizon. A disputed outstanding balance alone does not establish that it can be prevented.
- **Promotional improvement** uses `kind: promotion_improvement`, `eliminable_rate`, `demand_contribution_loss`, and `acknowledge_fixed_volume_basis: true`. Conditional gross improvement equals verified policy variance times the assumed eliminable proportion, under fixed volume and otherwise unchanged economics. Net contribution improvement subtracts the separately assumed contribution loss and both cost inputs. The demand adjustment is incremental at corrected policy economics and incorporates associated sales, refunds, recognized COGS, and variable costs. It excludes the policy discount effect already reflected in gross improvement.

Decimal calculations round gross and net figures half-up to cents. ROI equals net benefit divided by total implementation and additional costs, multiplied by 100. ROI is unavailable with zero total cost. The models preserve negative outcomes. Horizon costs are supplied totals and the horizon bounds the assumptions. The calculator does not prorate observed exposure, infer the timing of individual cash flows, annualize either modeled outcome, or forecast demand. Payback remains unavailable for the two new models. Proposals without scenario assumptions continue to support amount-free simulation.

| Browser example | Outstanding payment prevention | Promotional contribution improvement |
|---|---:|---:|
| Observed basis | $3,667.00 outstanding | $17,520.24 policy variance |
| Assumed proportion | 50% preventable | 25% eliminable |
| Horizon | 6 months | 6 months |
| Gross modeled effect | $1,833.50 | $4,380.06 |
| Assumed demand contribution loss | Unavailable for this model | $6,000.00 |
| Implementation cost | $75.00 | $75.00 |
| Additional horizon costs | $25.00 | $25.00 |
| Net modeled effect | $1,733.50 | −$1,719.94 |
| Modeled ROI | 1,733.50% | −1,719.94% |

The browser created and submitted both proposals, explicitly confirmed local approval, confirmed simulated execution, and reopened both histories after reload. A repeated execution request returned the original simulation in each case. Actual realized benefit was null and labeled unavailable on screen. Automated coverage also reapproved a revised version with changed costs and verified both the old and unapproved new versions could not simulate before renewal.

| Scenario | Proposal | Simulation |
|---|---|---|
| Outstanding | `b6b44d38-6cc3-40ae-8771-2d85f681235e` | `25afd07d-f409-43cf-94f7-51da96a097f8` |
| Promotional | `7e41d6f5-a7c6-407e-a182-ee515cbd4b02` | `0c792da4-9f3b-4458-9253-0f11d5d16a3a` |

## Performance and live regression

| Local operation | Observed duration |
|---|---:|
| Individual verification request | 79.22 ms |
| Source verification and evidence reconstruction within request | 23.67 ms |
| Reconciliation within the write transaction | 0.84 ms |
| Four-candidate verification batch | 81.85 ms |
| Portfolio retrieval | 88.32 ms |

`elapsed_ms` retains the existing read-side time. The new nullable `reconciliation_ms` covers reconciliation queries and opportunity writes after the dataset lock is acquired. Lock wait, verification history insertion, response encoding, and transport contribute to request duration. Historical verification rows and outcomes that never enter reconciliation carry no reconciliation measurement. This is a single local sample and the baseline was also exercised during validation.

### Authorized live flagship regression

After the initial approval rejection, the user explicitly authorized the scoped synthetic evidence transfer to the configured OpenAI provider. Approval review then permitted one genuine live Margin Deterioration Investigation. Investigation `225a5a3e-b405-44af-859f-7dc84f6e87cc` completed with `evidence_collection_ended` using the existing `gpt-5-mini` model and low planning reasoning effort. It used the Phase 4C objective, enterprise scope, unchanged dataset fingerprint, and the same budgets of 12 decisions, 20 tools, and 120 seconds. The selected comparisons covered calendar 2023 and 2024.

| Run | Completion | Execution | Provider time | OpenAI requests / MCP calls | Input / output / reasoning tokens | Estimated inference cost |
|---|---|---:|---:|---:|---:|---:|
| Phase 4C flagship | Completed | 10.04 s | 6.84 s | 3 / 3 | 5,262 / 702 / 320 | $0.002720 |
| Phase 4C repeat | Completed | 9.64 s | 5.36 s | 4 / 2 | 3,785 / 629 / 256 | $0.002204 |
| Phase 5B flagship | Completed | 13.56 s | 10.68 s | 3 / 3 | 5,425 / 828 / 448 | $0.00301225 |

The Phase 5B run was about 3.52 seconds slower than the first Phase 4C run and 3.92 seconds slower than the repeat. Provider time rose by about 3.85 and 5.32 seconds respectively. The MCP calls recorded 1.24 seconds in aggregate, with zero retries and all three calls successful. The measured provider component accounts for the increase in this sample. One run with a different evidence path cannot establish sustained latency or explain the provider's timing variation.

The model selected the margin variance, enterprise financial variance, and fulfillment-cost variance tools. This path covered fulfillment rather than the promotion comparison selected in Phase 4C. The report reproduced the **$14,481,682.31 net sales decline**, **$45,683,087.38 contribution decline**, and **$40,033,374.16 adverse gross COGS bridge effect**. The gross COGS effect remained in the contribution bridge. The pipeline reported **$4,308.00 in observed fulfillment policy variance** across three disjoint cohorts, with no historical recovery, recurring savings, or realized benefit reported. The amount covers the returned fulfillment cohorts and cannot be compared as a like-for-like policy total with Phase 4C's $36,985.47 promotion variance.

A read-only PostgreSQL check matched all five report findings and both report calculation sets to persisted MCP outputs. It recomputed the bridge and each cohort's observed and expected cost, reconciled classified amounts over disjoint economic keys, and confirmed the existence and relevance of all 30 cited source records. One supported cohort recorded **$2,682.00** in fulfillment cost against **$894.00** expected, leaving **$1,788.00** of observed variance. Its evidence includes sale `c188157b-d6be-47f2-8650-8393a48f8cf2` and fulfillment `92527896-5be8-4a6c-95ee-a7a7259d52d4`. A legitimate comparator recorded **$1,440.00** against **$1,440.00** expected, with no exposure. Its contradictory evidence includes sale `88edcabf-cd51-43be-afc8-00b81995bd41` and fulfillment `8d1488fd-8ad0-4983-9506-57e5f99e8b28`. The read-only check reused deterministic financial arithmetic and created no portfolio verification or remediation records.

The live request used the existing local investigation API. The local audit trace is `.phase5/phase5b/live-flagship.json`. The source check used the existing application container.

```bash
docker compose exec -T backend python -c "$(cat .phase5/phase5b/live-check.py)" < .phase5/phase5b/live-flagship.json
```

## Dataset, security, and repository

The original PostgreSQL volume was retained. Docker Compose recreated the database container when building the data tools and reused that volume. Validation returned **426,631 facts** and fingerprint `b69545e60b7db249fccd523f74fa5c65161b08c9201023774bcd3ed5d760ff85`. The new deterministic baseline matched the prior Phase 5 baseline field for field after excluding execution ID and timing fields. This sample took 3,018.82 ms during regression work versus the prior 1,927.91 ms sample. A serial rerun after the other jobs finished took 1,702.19 ms and also matched all non-timing outputs. The outputs, source evidence, and classified totals matched.

The PostgreSQL permission regression verified that both application and MCP roles can read source records and cannot write to them, and neither role is a superuser. Only the application role can insert verification records. Neither role can rewrite or delete approval events. The application runtime had neither evaluation code nor a manifest mount. The inspected portfolio response contained no configured credential values. Automated backend regression also exercised the credential-free path and genuine local MCP tool transport.

The Git index was empty and the repository had no initial commit. All project files remain untracked. No staging, commits, pushes, or publication occurred.

## Implementation inventory

| Files | Change |
|---|---|
| `backend/app/analytics/finance.py` | Add validated conditional assumptions, formulas, and separate modeled classifications |
| `backend/app/portfolio/contracts.py`, `api.py`, `service.py` | Extend scenario contracts across proposals and simulations, aggregate latest candidate status, and measure reconciliation |
| `backend/tests/test_portfolio.py` | Cover persisted status changes, cross-mode provenance, ambiguous overlap, conditional scenarios, and renewed approval |
| `frontend/src/portfolio.tsx`, `styles.css`, `portfolio.test.tsx` | Show pending counts, conditional inputs, and separately labeled outcomes |
| `docs/phase-5b-validation.md`, `docs/phase-5-validation.md` | Record current validation and link the historical report |

The complete backend suite passed **56** tests against PostgreSQL with one existing TestClient deprecation warning. All **14** frontend tests passed. The standalone TypeScript check and Vite production build passed. Chromium passed both scenario workflows at a 390 × 844 viewport.

Existing remediation create and revise routes accept the same extended scenario union. Proposal and simulation reads expose the typed scenario result. The historical scenario shape, Phase 3 scenario endpoint, and approval transition API remain compatible. There are no new routes or migrations.

## Docker commands

The test database was the dedicated `profit_intelligence_phase2_test` database. The local browser script and sample outputs were kept under ignored `.phase5/phase5b/`.

```bash
docker compose build backend frontend
docker compose --profile data run --build --rm -T -e POSTGRES_DB=profit_intelligence_phase2_test -e OPENAI_API_KEY= --entrypoint python data -m pytest -q -p no:cacheprovider --tb=short
docker compose --profile data run --build --no-deps --rm -T -e POSTGRES_DB=profit_intelligence_phase2_test -e OPENAI_API_KEY= --entrypoint python data -m pytest -q -p no:cacheprovider --tb=short > .phase5/phase5b/backend-tests.log 2>&1
docker compose --profile data run --rm -T data validate > .phase5/phase5b/dataset.json
docker compose up --no-deps -d --wait backend frontend
docker compose exec -T frontend npm test
docker compose exec -T frontend npm run typecheck
docker compose exec -T frontend npm run build
docker run --rm -i --network container:autonomous-profit-intelligence-frontend-1 mcr.microsoft.com/playwright:v1.58.2-noble sh -ec 'cd /tmp && npm install --no-audit --no-fund playwright@1.58.2 && cat > browser.cjs && node browser.cjs' < .phase5/phase5b/browser.cjs > .phase5/phase5b/browser.out 2>&1
```

The baseline used `docker compose exec -T backend python -` with the following stdin, saving stdout to `.phase5/phase5b/baseline.json` and to `.phase5/phase5b/baseline-serial.json` for the serial repeat.

```python
from urllib.request import Request,urlopen
req = Request('http://127.0.0.1:8080/api/v1/analytics/baseline/run', data=b'{}',headers={'Content-Type':'application/json'})
print(urlopen(req).read().decode())
```

Runtime isolation also used `docker compose exec -T backend python -`. The script asserted `find_spec('evaluation') is None`, `/evaluation` is absent, and none of the configured secret values appeared in the portfolio response. Permission checks used `docker compose exec -T db sh -ec 'psql -X -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"'` with this query.

```sql
SELECT role, has_table_privilege(role,'enterprise.invoice','SELECT') AS source_read,
    has_table_privilege(role,'enterprise.invoice','INSERT,UPDATE,DELETE') AS source_write,
    has_table_privilege(role,'investigation.verification','INSERT') AS verification_insert,
    has_table_privilege(role,'investigation.remediation_approval','UPDATE,DELETE') AS approval_rewrite, rolsuper
FROM (VALUES ('profit_app'),('profit_reader')) AS roles(role)
JOIN pg_roles ON rolname = role;
```
