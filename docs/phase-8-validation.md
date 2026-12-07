# Phase 8 local release preparation

## Executive packaging

The [README](../README.md) opens with the commercial proposition and the actual executive dashboard. It presents the fictional enterprise scale, profitability bridge, separate exposure classifications, measured live run, independent synthetic confirmation, and automated tests. The flagship use case links investigation evidence to verification, approval, and simulation. The contribution decline and adverse gross COGS effect remain descriptive bridge results. Historical cash exposure, outstanding payments, observed policy variance, and conditional modeled outcomes remain separate. Actual realized benefit is unavailable.

| Deliverable | Purpose |
|---|---|
| [Executive demo](executive-demo.md) | Timed walkthrough, exact UI actions, and an adverse scenario and approval example |
| [Local development](local-development.md) | Verified Compose quick start, safe shutdown, optional live configuration, and testing |
| [Architecture](architecture.md) | Runtime and evaluation diagram, official MCP integration, financial reconstruction, and approval boundaries |
| [Evaluation](evaluation.md) | Population counts, original and independent results, preserved corrections, and reproduction guide |
| [Security and limitations](security-and-limitations.md) | Implemented controls and limits of the evidence |
| [Screenshot gallery](screenshots.md) | Ten existing application captures |
| [CI workflow](../.github/workflows/ci.yml) | Credential-free backend, PostgreSQL, frontend, TypeScript, and build checks |
| [Proposed publication inventory](publication-inventory.txt) | Every intended path as reviewed locally |

Phase 8 changed documentation, ignore rules, and CI only. The application code, migrations, lockfiles, previous reports, screenshots, and frozen evaluation results were preserved.

## Screenshot review

The README features `01-executive-overview.png`. Links cover audit, active deterministic investigation, completed report, portfolio, scenario, simulated remediation history, and independent confirmation. The gallery adds the prior technical and challenge evaluation views. All ten actual 1440 × 900 application captures were visually reviewed. Fine text in an inline GitHub preview can also be read in the linked full-resolution file. No credential value, personal path, or case-level ground-truth label was visible.

## Release validation

- An isolated clean start passed in Compose project `api-phase8-rc` on ports 18085 and 18086, with independent database and evaluation volumes and credential-free configuration. Bootstrap, migrations, standard demo generation, startup, health, FastAPI docs, and enterprise overview passed.
- Clean-start and original baseline results matched the previously preserved baseline after removing execution ID and timings. The original database still validates at **426,631 facts** and fingerprint `b69545e60b7db249fccd523f74fa5c65161b08c9201023774bcd3ed5d760ff85`.
- **67 backend tests** passed against a freshly provisioned PostgreSQL test database with one existing TestClient deprecation warning. **20 frontend tests**, TypeScript compilation, and the production build passed. Main JavaScript was 301.56 kB, the lazy chart was 355.27 kB, and CSS was 20.01 kB before gzip.
- Chromium confirmed the landing page and initially empty portfolio, opened the margin preset, and completed a deterministic investigation with eight MCP calls and zero model requests. It verified a supported finding and opened the opportunity and evaluation views. There were zero console errors and failed HTTP responses. Run ID `04b110db-aa41-4c51-9826-cb55b97a682b`.
- CI YAML parsed locally and the shell blocks passed Bash syntax validation. Equivalent Docker commands ran locally. GitHub-hosted CI has no run yet. CI uses read-only repository permissions and a pinned checkout action. The workflow has no deployment or publication step.
- Relative documentation links and screenshot paths resolved locally. The isolated project was shut down without removing volumes. The original application remained operational.

The release smoke test covered investigation and verification. The full approval and simulation walkthrough retains its earlier validation, as does the patched dependency scan. No live OpenAI request was initiated. Known limitations include real-world audit accuracy, local approval identity, provider variability, and PostgreSQL planner statistics in reused test databases.

## Hygiene and local sensitive-information review

The exact inventory contains **151 files**, approximately **2.6 MB** before Git compression, including ten curated PNGs. It includes source code, lockfiles, migrations, tests, synthetic generators, documentation, synthetic scored evaluation artifacts, and sanitized frontend aggregates. Evaluation manifests and raw captures remain outside the publication set and application runtime.

The local review compared proposed file contents with non-default credential values from the local environment without printing those values. It checked common provider, GitHub, AWS, Slack, and private-key signatures, personal path patterns, and unrelated enterprise references. No matching indicator was found in intended files. The review used local pattern checks and screenshot inspection, with no external scanning upload. The actual `.env` is excluded and `.env.example` contains an empty provider key and public demo defaults.

Updated ignore rules explicitly exclude local workspace configuration directories, Phase 8 scratch files, and common private-key files. Docker also excludes documentation and CI files from its build context. Existing environment files, caches, databases, ignored logs, and raw browser evidence were preserved. The owner should review the exact inventory and confirm inclusion of the fictional case-level evaluation reports and screenshots before sharing.

## Proposed GitHub metadata and status

| Item | Proposed value |
|---|---|
| Repository name | `autonomous-profit-intelligence` |
| Description | Autonomous enterprise financial intelligence platform for profitability investigation, evidence-backed financial verification, and management decision support. |
| Topics | `artificial-intelligence`, `agentic-ai`, `model-context-protocol`, `financial-intelligence`, `enterprise-ai`, `financial-analytics`, `fastapi`, `react`, `postgresql`, `decision-support` |

The branch is unborn `main` with zero index entries and no configured remotes. The work remains in the working tree. No license was added. The local acceptance checks passed. GitHub rendering and hosted CI await an actual repository and run. The package is ready for owner review and separately authorized publication.

Retain these commands for the later authorized publication step. Review the staged list and diff before committing and substitute the URL of the separately created repository.

```bash
git add --pathspec-from-file=docs/publication-inventory.txt
git status --short
git diff --cached --stat
git diff --cached --check
git commit -m "Prepare financial intelligence portfolio release"
git remote add origin 'https://github.com/OWNER/autonomous-profit-intelligence.git'
git push -u origin main
```

No staging, commit, remote creation or addition, push, visibility change, or publication occurred.

## Docker commands executed

```bash
export FRONTEND_PORT=18085 BACKEND_PORT=18086 OPENAI_API_KEY=
docker compose --env-file .env.example -p api-phase8-rc up --build --wait db
docker compose --env-file .env.example -p api-phase8-rc --profile data run --build --rm -T data migrate
docker compose --env-file .env.example -p api-phase8-rc --profile data run --rm -T data generate --profile demo --seed 482391 --start 2023-01-01 --months 24
docker compose --env-file .env.example -p api-phase8-rc up --build --wait
docker compose --env-file .env.example -p api-phase8-rc config --quiet
docker compose --env-file .env.example -p api-phase8-rc exec -T db sh -ec 'createdb -U "$POSTGRES_USER" profit_intelligence_phase2_test'
docker compose --env-file .env.example -p api-phase8-rc exec -T db sh /docker-entrypoint-initdb.d/10-enterprise-roles.sh profit_intelligence_phase2_test
docker compose --env-file .env.example -p api-phase8-rc --profile data run --no-deps --rm -T -e POSTGRES_DB=profit_intelligence_phase2_test data migrate
docker compose --env-file .env.example -p api-phase8-rc --profile data run --no-deps --rm -T -e POSTGRES_DB=profit_intelligence_phase2_test --entrypoint python data -m pytest -q -p no:cacheprovider
docker compose --env-file .env.example -p api-phase8-rc run --no-deps --rm -T frontend npm test
docker compose --env-file .env.example -p api-phase8-rc run --no-deps --rm -T frontend npm run typecheck
docker compose --env-file .env.example -p api-phase8-rc run --no-deps --rm -T frontend npm run build
docker run --rm -i --network container:api-phase8-rc-frontend-1 mcr.microsoft.com/playwright:v1.58.2-noble sh -ec 'cd /tmp && npm install --no-audit --no-fund playwright@1.58.2 && cat > browser.cjs && node browser.cjs' < .phase8/browser.cjs > .phase8/browser.log 2>&1
docker compose --env-file .env.example -p api-phase8-rc down
docker volume inspect --format '{{.Name}}' api-phase8-rc_postgres-data api-phase8-rc_evaluation-manifests autonomous-profit-intelligence_postgres-data
```

In the original project context, `docker compose --profile data run --no-deps --rm -T data validate` captured the original fingerprint. Local `curl` requests used the release and original loopback ports for health, documentation, and financial outputs. Baseline requests posted an empty JSON object to `/api/v1/analytics/baseline/run`. Browser and release outputs remain local under ignored `.phase8/`.
