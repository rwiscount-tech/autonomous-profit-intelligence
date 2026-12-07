# Local setup and tests

## Run a credential-free demo

Use Docker Engine with Compose v2 on Linux or Docker Desktop on Windows or macOS. With Windows WSL2, enable Docker Desktop integration for the distribution and run the Bash commands inside it. If the Windows Docker CLI is on the WSL path, `docker.exe compose` works in place of `docker compose`. Use an extracted or checked-out repository directory as the working directory.

```bash
cp -n .env.example .env
export OPENAI_API_KEY=
docker compose config --quiet
docker compose up --build --wait db
docker compose --profile data run --build --rm -T data migrate
docker compose --profile data run --rm -T data generate --profile demo --seed 482391 --start 2023-01-01 --months 24
docker compose up --build --wait
```

The example environment uses local demonstration role passwords and loopback frontend and API ports. New PostgreSQL volumes initialize roles automatically. The identical generation configuration is a verified no-op on an initialized volume. For an earlier volume created before the role bootstrap, apply the idempotent bootstrap before migration with `docker compose exec -T db sh /docker-entrypoint-initdb.d/10-enterprise-roles.sh`. A different dataset configuration is rejected by default.

- Executive Overview at [localhost:8085/overview](http://localhost:8085/overview)
- FastAPI documentation at [localhost:8086/docs](http://localhost:8086/docs)
- Liveness and readiness at [localhost:8086/health/live](http://localhost:8086/health/live) and [localhost:8086/health/ready](http://localhost:8086/health/ready)

```bash
curl -fsS http://localhost:8086/health/live
curl -fsS http://localhost:8086/health/ready
docker compose --profile data run --rm -T data validate
docker compose down
```

The shutdown command retains the PostgreSQL and evaluation volumes. On PowerShell, use `docker compose --env-file .env.example` in the startup commands for a credential-free run with the bundled defaults. Clear any inherited provider setting with `Remove-Item Env:OPENAI_API_KEY -ErrorAction SilentlyContinue` first. Use `curl.exe` for HTTP checks.

## Optional live execution

The default walkthrough uses no paid service. To enable optional live tool selection, set `OPENAI_API_KEY` in your local ignored `.env`, unset any shell override with `unset OPENAI_API_KEY`, then run `docker compose up -d --wait backend`. The default model is `gpt-5-mini`. A live execution can send scoped synthetic evidence to the provider. Use it only with the required authorization. See [investigation configuration](investigation-engine.md).

## Automated checks

Use a separate Compose project on a new workstation or a known dedicated test database. The following provisioning is for a fresh dedicated database, and `createdb` can be skipped if it already exists.

```bash
docker compose exec -T db sh -ec 'createdb -U "$POSTGRES_USER" profit_intelligence_phase2_test'
docker compose exec -T db sh /docker-entrypoint-initdb.d/10-enterprise-roles.sh profit_intelligence_phase2_test
docker compose --profile data build data
docker compose --profile data run --no-deps --rm -T -e POSTGRES_DB=profit_intelligence_phase2_test data migrate
docker compose --profile data run --no-deps --rm -T -e POSTGRES_DB=profit_intelligence_phase2_test -e OPENAI_API_KEY= --entrypoint python data -m pytest -q -p no:cacheprovider
docker compose exec -T frontend npm test
docker compose exec -T frontend npm run typecheck
docker compose exec -T frontend npm run build
```

On a reused test database, stale planner statistics can make the procurement query exceed its statement budget. Refresh statistics in that dedicated database with `docker compose exec -T db sh -ec 'psql -U "$POSTGRES_USER" -d profit_intelligence_phase2_test -c "ANALYZE"'` and rerun the test suite. [Observed regression and resolution](phase-7b-validation.md)
