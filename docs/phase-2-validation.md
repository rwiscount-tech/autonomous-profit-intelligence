# Phase 2 implementation report

## Implementation and files

- Added `backend/app/enterprise_schema_v1.py` for SQLAlchemy table models and `backend/app/enterprise.py` for the read-only overview. Updated `backend/app/main.py` to register the route.
- Added Alembic revision `0002` for enterprise, procurement, expenses, and sales tables and grants. Revision `0003` keeps evaluation case configuration outside operational metadata. Updated `backend/alembic/env.py` to reference the enterprise models. Phase 1's `0001` remains the migration baseline.
- Added `backend/synthetic/` for profile configuration, master data, contracts, procurement, expenses, promotions, sales, returns, case overlays, manifest and evidence, fingerprinting, persistence, validation, and the CLI. Added `backend/tests/test_enterprise.py` for PostgreSQL-backed Phase 2 tests.
- Added `database/Dockerfile` and `database/bootstrap.sh` for fresh and existing volume role initialization. Updated `backend/Dockerfile`, `docker-compose.yml`, `.dockerignore`, `.env.example`, and `.gitignore` for the normal runtime and isolated tooling.
- Added `frontend/src/overview.tsx` and `frontend/src/overview.test.tsx`. Updated `frontend/src/main.tsx` and `frontend/src/styles.css` for the Executive Overview page. Updated the README and added [the methodology and data model](synthetic-data.md).

The generator uses integer units, decimal money, sparse daily sales aggregates, deterministic opaque identifiers, ordered batch insertion, and in-transaction reconciliation. Canonical hashing operates over business records. The three-service runtime uses a read-only application connection. The opt-in tools container owns generation and gets the only manifest mount. PostgreSQL tests confirmed that application and investigation logins lack table writes, DDL privileges, and access to private metadata fields. The normal application cannot import the generator or see the manifest directory and receives only its own credential.

## Generated demo

**Configuration.** Demo profile, seed 482391, 24 months, USD, starting January 1, 2023 and ending just before January 1, 2025. Latest complete 12 months cover calendar 2024. The annual result is 0.0076% above the $2 billion target and within the ±5% tolerance.

| Table | Rows | Table | Rows |
| --- | ---: | --- | ---: |
| dataset | 1 | enterprise | 1 |
| store | 1,500 | vendor | 800 |
| category | 8 | product | 10,000 |
| contract | 800 | term | 20,000 |
| authorized_exception | 6 | purchase_order | 20,024 |
| purchase_line | 20,024 | invoice | 32,060 |
| invoice_line | 32,060 | adjustment | 1,165 |
| payment | 30,673 | allocation | 30,673 |
| expense_category | 5 | expense | 12,036 |
| promotion | 1,262 | sale | 185,060 |
| refund | 16,786 | fulfillment | 46,070 |

**Combined financial and operational fact records.** 426,631.

| Financial metric | Calendar 2024 | Full reporting period |
| --- | ---: | ---: |
| Gross sales | $2,027,952,901.43 | $4,069,554,402.56 |
| Discounts | $814,555.40 | $1,709,359.25 |
| Refunds | $26,985,993.11 | $53,058,655.16 |
| Net sales | **$2,000,152,352.92** | **$4,014,786,388.15** |
| Gross COGS | $1,176,910,683.74 | $2,321,245,082.64 |
| Returned inventory cost recovery | $15,586,344.76 | $30,189,497.41 |
| Recognized COGS | $1,161,324,338.98 | $2,291,055,585.23 |
| Variable fulfillment costs | $26,390,350.16 | $53,172,387.98 |
| Contribution profit | $812,437,663.78 | $1,670,558,414.94 |
| Contribution margin | 40.62% | 41.61% |
| Operating expenses | $3,837,457.00 | $7,681,138.40 |

| Case category | Genuine | Benign |
| --- | ---: | ---: |
| Expense | 10 | 10 |
| Procurement | 10 | 10 |
| Margin | 10 | 10 |
| **Total** | **30** | **30** |

## Verification and performance

The persisted business fingerprint and same-configuration reproduction were `b69545e60b7db249fccd523f74fa5c65161b08c9201023774bcd3ed5d760ff85`. The reproduced manifest matched the isolated manifest. Seed 482392 produced `33a113575c0c6196cb05f44d4e0971a523ad4ed0f2d86fb5bc18cc01336daee4`. The small-profile tests also verified differing sale quantities with a changed seed.

| Measure | Observed result |
| --- | ---: |
| Demo generation, insertion, and pre-commit verification | 78.152 s |
| Database size from pg_database_size | 104,249,011 bytes |
| Demo database and manifest validation | 45.720 s |
| Same and alternate seed reproducibility checks combined | 23.066 s |
| Overview API minimum / median / p95 / maximum | 239.897 / 304.323 / 361.946 / 363.778 ms |

Latency used 20 sequential successful requests to localhost port 8086 after three warm-up requests. This is a single local Docker Desktop measurement on an Intel Core 7 150U. The Linux VM reported 12 logical CPUs and 8,162,918,400 bytes of memory, with no separate backend container CPU or memory cap. Concurrent Docker verification and local storage activity can affect the measurements.

- Backend suite on the dedicated PostgreSQL database passed **24 tests**, including 10 Phase 1 tests. Phase 1 also passed separately in the normal runtime. The suite exercised corruption failures, optional contractual exceptions, returns, exact accounting, small-profile regeneration, manifest consistency, real read-only permissions, and generated and empty HTTP states.
- Frontend suite passed **6 tests**. TypeScript compilation and Vite production build passed. The build emitted a 240.21 kB JavaScript bundle and a 6.83 kB stylesheet before compression.
- Chromium verified live API metrics at mobile width, separate annual and full-period financial figures, and access to the Phase 1 system page.
- Docker Compose configured successfully. All three runtime services are healthy. The existing volume upgraded in place to Alembic `0003 (head)`. Liveness, readiness, and system metadata returned HTTP 200. The backend had zero mounts, the manifest URL returned HTTP 404, and no OpenAI API key was present in the runtime.
- A repeated demo generation returned `verified_noop` in 45.756 seconds after verifying the existing records and isolated manifest.
- A disposable fresh PostgreSQL container initialized the roles automatically and authenticated the non-superuser application role.

## Docker commands

Docker Desktop was accessed through the Windows CLI from WSL. The principal build, migration, generation, and verification commands were:

```bash
docker.exe compose config --quiet
docker.exe compose build db
docker.exe compose up -d --wait db
docker.exe compose exec -T db sh /docker-entrypoint-initdb.d/10-enterprise-roles.sh
docker.exe compose --profile data build data backend
docker.exe compose --profile data run --rm -T data migrate
docker.exe compose --profile data run --rm -T data generate --profile demo --seed 482391 --start 2023-01-01 --months 24
docker.exe compose up --build --wait
docker.exe compose exec -T backend python -m pytest -q -p no:cacheprovider
docker.exe compose exec -T frontend npm test
docker.exe compose exec -T frontend npm run build
docker.exe compose exec -T db sh -ec 'psql -X -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"' <<'SQL'
SELECT 'CREATE DATABASE profit_intelligence_phase2_test' WHERE NOT EXISTS (
  SELECT FROM pg_database WHERE datname = 'profit_intelligence_phase2_test'
) \gexec
SQL
docker.exe compose exec -T db sh /docker-entrypoint-initdb.d/10-enterprise-roles.sh profit_intelligence_phase2_test
docker.exe compose --profile data run --rm -T -e POSTGRES_DB=profit_intelligence_phase2_test data migrate
docker.exe compose --profile data run --rm -T -e POSTGRES_DB=profit_intelligence_phase2_test --entrypoint python data -m pytest -q -p no:cacheprovider --tb=short
docker.exe compose --profile data run --rm -T data validate --with-manifest --reproduce
docker.exe compose --profile data run --rm -T data generate --profile demo --seed 482391 --start 2023-01-01 --months 24
docker.exe compose --profile data run --rm -T --entrypoint alembic data current
docker.exe compose ps
docker.exe inspect --format '{{len .Mounts}} mounts' autonomous-profit-intelligence-backend-1
```

Chromium used the following disposable container with a smoke script supplied on standard input:

```bash
docker.exe run --rm -i --network container:autonomous-profit-intelligence-frontend-1 -w /tmp/browser-check mcr.microsoft.com/playwright:v1.58.2-noble sh -ec 'npm install --no-save --no-package-lock playwright@1.58.2 >&2; exec node -'
```

## Deviations, limitations, and Git

The implementation follows the requested architecture. The database uses a project-derived image to install the role bootstrap while retaining PostgreSQL 17 and the existing data volume. The frontend uses Vite preview for local demonstration. The committed-charge and contribution simulations use documented simplifications, including annual representative replenishment, period-start operating expense recognition, and fixed-unit policy variances. The backend tests still emit the Phase 1 Starlette HTTPX deprecation warning. No Phase 2 acceptance criterion is outstanding.

The project remains on `main` with no commits, no staged changes, and no remotes. All 57 project files are untracked. Nothing was committed, pushed, or published.
