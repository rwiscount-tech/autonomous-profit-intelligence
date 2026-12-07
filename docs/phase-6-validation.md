# Phase 6 executive frontend validation

## Design direction

The existing frontend exposed the analytical and approval workflows through dense forms, generic lists, and technical timelines. The overview showed annual and full-period totals but gave little context about the movement in contribution profit. Verification required reselecting an investigation, and opportunity and approval views did not consistently preserve detail links.

Phase 6 uses a navy navigation rail, light financial surfaces, and restrained teal actions. Tabular numerals, explicit reporting periods, and shared labels carry across screens. Adverse financial movements use a muted red with signed amounts. Approval, observed policy variance, and simulation have explicit text labels. Content follows executive summaries into source evidence and technical details.

| Page | Changes |
|---|---|
| Executive Overview | Latest complete period KPIs, comparable annual changes, contribution bridge, classified exposure, prioritized eligible opportunities, and a direct margin investigation preset |
| Enterprise Audit | Reporting scope and execution summary, domain, finding status, classified exposure and materiality filters, contradictory evidence, and selected-candidate handoff |
| Investigations | Executive objective, programmed and live mode explanations, observable SSE activity, evidence and financial findings, technical details, and direct verification links |
| Opportunities | Candidate status separated from unique exposures, prioritized and filterable table, shareable opportunity details, source reconstruction, assumptions, and conditional projections |
| Remediation | State-filtered decision queue with deep links, verified evidence and modeled results, separate confirmation dialogs, and persistent approval and simulation history |
| System & Evaluation | Readiness, dataset dimensions, configured model and available modes, analytical coverage, and explicitly historical synthetic validation and live observations |

The component inventory includes the navigation, heading, metric, and status notice components in `frontend/src/design.tsx`, the contribution bridge in `performance.tsx`, and the native confirmation dialog in `portfolio.tsx`. The main shell, shared CSS, overview, audit, investigation, and portfolio views were updated. `system-page.tsx` and `reporting-period.ts` were added. `executive.test.tsx` adds focused presentation tests. The existing negative-outcome assertion was adapted to the new styled markup while preserving the exact classification and signed value check.

## API and financial presentation

The frontend uses the existing enterprise overview, comparison, investigation SSE, verification, opportunity, and remediation APIs. The investigation capabilities response now includes the configured model identifier. Baseline verification accepts an optional reporting period for the audit handoff and rejects out-of-scope candidates. Existing full-period verification remains compatible. A promotional projection requires verified promotional economic keys, so fulfillment-cost policy variance cannot be modeled as a promotion improvement. Both checks are enforced server-side. There is no migration, new dependency, or change to agent planning, model configuration, or execution budgets.

The overview compares two adjacent annual windows only if they both fall within the active dataset. The waterfall presents cumulative changes against prior contribution. The largest four absolute drivers appear individually, and smaller movements are grouped. Before drawing, the chart checks that signed movements reconcile to the reported change and that the two endpoints reconcile. A disclosure includes the precise prior and current balances and every original component, including residual. An unavailable comparison or incomplete bridge is disclosed without estimating the missing data.

Portfolio amounts retain their source classifications. The dashboard shows historical cash exposure, outstanding payment exposure, and observed policy variance separately. Approval views distinguish modeled scenarios and simulated outcomes from actual realized benefit. Conditional projections use explicitly entered assumptions, and negative projections render as signed values. The remediation dialogs preserve server approval checks and versioning.

## Accessibility and responsiveness

Navigation has current-page semantics and a skip link. Focus is visible, forms are labeled, modal decisions can be dismissed with Escape, and the initiating control receives focus again. Text labels and status messages supplement color. The waterfall includes an accessible exact-value disclosure. Wide data tables use contained horizontal scrolling. These are targeted browser and visual checks, with no claim of a full WCAG conformance audit.

## Executive browser workflow

Chromium opened the Executive Overview, followed the margin preset, and completed a credential-free investigation with eight MCP tool calls and zero model requests. The active screenshot captured an actual analytical operation at 3.0 seconds elapsed. The browser inspected persisted tool results and opened supporting and contradictory records. It followed the selected promotion candidate into independent verification, viewed the reconciled opportunity, and entered a six-month scenario with 25% assumed eliminability, $9,000.00 assumed demand contribution loss, $75.00 implementation cost, and $25.00 additional costs. The verified exposure was $13,707.54 in observed policy variance. The modeled gross contribution improvement was $3,426.89 and net improvement was **−$5,673.11**.

Chromium created and submitted the remediation proposal, confirmed local approval and simulation separately, then reloaded the decision history. It confirmed that actual realized benefit remained unavailable. The keyboard check reached the skip link and exercised Escape and focus return from both confirmation dialogs. Enterprise Audit was run against PostgreSQL and the browser used its status and domain filters and selected-candidate handoff.

| Workflow record | Identifier |
|---|---|
| Investigation | `f9a34055-18cb-40d5-998b-9d2101e9fc2f` |
| Verification | `9742a805-7420-48df-abeb-1311079f10d8` |
| Opportunity | `be7009dc3ebdb5111145da2ef143348e09eb455c8dbbb81840f543a1352f9090` |
| Proposal | `8727a643-040c-4f3a-909a-14e3a34d7f03` |
| Simulation | `d9d92a31-672a-4e2e-bd73-3e869172c232` |

The workflow and route passes recorded no browser errors or unexpected failed requests. All six destinations rendered at **1920 × 1080**, **1440 × 900**, **1280 × 800**, and **390 × 844** with the expected current-navigation indicator and no horizontal page overflow. The complete write-enabled local application-state workflow used the desktop viewport. Mobile was a responsive route and controlled-state check. In separate controlled browser requests, loading, overview HTTP error, and empty portfolio messages were exercised.

| Route | Local navigation to checked content |
|---|---:|
| Executive Overview, with contribution bridge | 2.90–4.40 s |
| Enterprise Audit heading | 51–122 ms |
| Investigations heading | 36–84 ms |
| Opportunities, with results table | 109–259 ms |
| Remediation heading | 49–83 ms |
| System & Evaluation, with model configuration | 75–106 ms |

The overview waits for the existing PostgreSQL comparison query and the lazy chart code. Metrics and exposure data load independently. These local Chromium observations used four viewport passes while some other validation work was running. The routes have different readiness criteria and the numbers are unsuitable for a comparative speed claim.

### Screenshots

The 1440 × 900 captures below use the running application and actual demonstration records. The screenshot directory contains no credential values or evaluation manifests.

1. [Executive Overview](screenshots/01-executive-overview.png)
2. [Enterprise Audit results](screenshots/02-enterprise-audit.png)
3. [Active deterministic investigation](screenshots/03-investigation-activity.png)
4. [Completed investigation report](screenshots/04-investigation-report.png)
5. [Opportunity portfolio](screenshots/05-opportunity-portfolio.png)
6. [Opportunity scenario with a negative modeled result](screenshots/06-opportunity-scenario.png)
7. [Remediation decisions and simulation](screenshots/07-remediation-history.png)
8. [System & Evaluation](screenshots/08-system-evaluation.png)

## Regression and integrity

The complete backend suite passed 56 tests with one existing TestClient deprecation warning. All 18 frontend tests passed. TypeScript compilation and Vite production build passed. The production build contained a **297.17 kB main JavaScript chunk** (91.62 kB gzip), a **355.27 kB lazy chart chunk** (106.49 kB gzip), and **19.99 kB CSS** (5.50 kB gzip). The main script grew from Phase 5B's 273.04 kB. Chart code loads separately once the comparison is available. No page speed improvement is inferred from these sizes.

Dataset validation reported 426,631 facts and fingerprint `b69545e60b7db249fccd523f74fa5c65161b08c9201023774bcd3ed5d760ff85`. The existing PostgreSQL volume was preserved. The deterministic baseline matched the prior run after excluding execution ID and measured durations. The concurrent baseline sample took 5.46 seconds. A serial rerun after Chromium finished took 1.96 seconds and matched the same non-timing results. Volume access, data comparison, and validation did not modify financial source records.

PostgreSQL checks confirmed source-table read access and denied source writes for the app and MCP roles. The MCP role could not insert verification records. Neither role could rewrite approval records or act as a superuser. During browser validation the application had no OpenAI key, ground-truth mount, or evaluator package. The capability, portfolio, and enterprise overview responses did not contain configured database credentials. No live OpenAI requests were initiated. After the browser checks, the existing local provider configuration was restored and capabilities reported gpt-5-mini as configured.

## Docker commands

```bash
docker compose build frontend backend
OPENAI_API_KEY= docker compose up --no-deps -d --wait backend frontend
docker compose build frontend
OPENAI_API_KEY= docker compose up --no-deps -d --wait frontend
docker compose --profile data run --build --no-deps --rm -T -e POSTGRES_DB=profit_intelligence_phase2_test -e OPENAI_API_KEY= --entrypoint python data -m pytest -q -p no:cacheprovider --tb=short
docker compose --profile data run --no-deps --rm -T data validate
docker compose exec -T frontend npm test
docker compose exec -T frontend npm run typecheck
docker compose exec -T frontend npm run build
docker run --rm -i --network container:autonomous-profit-intelligence-frontend-1 --user "$(id -u):$(id -g)" -e HOME=/tmp --mount "type=bind,source=$PWD/docs/screenshots,target=/shots" mcr.microsoft.com/playwright:v1.58.2-noble sh -ec 'cd /tmp && npm install --no-audit --no-fund playwright@1.58.2 && cat > executive.cjs && node executive.cjs' < .phase6/executive.cjs
docker run --rm -i --network container:autonomous-profit-intelligence-frontend-1 --user "$(id -u):$(id -g)" -e HOME=/tmp -e ROUTES_ONLY=1 mcr.microsoft.com/playwright:v1.58.2-noble sh -ec 'cd /tmp && npm install --no-audit --no-fund playwright@1.58.2 && cat > executive.cjs && node executive.cjs' < .phase6/executive.cjs
docker run --rm -i --network container:autonomous-profit-intelligence-frontend-1 --user "$(id -u):$(id -g)" -e HOME=/tmp --mount "type=bind,source=$PWD/docs/screenshots,target=/shots" mcr.microsoft.com/playwright:v1.58.2-noble sh -ec 'cd /tmp && npm install --no-audit --no-fund playwright@1.58.2 && cat > screenshots.cjs && node screenshots.cjs' < .phase6/screenshots.cjs
docker compose up --no-deps -d --wait backend
```

Baseline and runtime isolation checks used `docker compose exec -T backend python -` with stdin scripts. The baseline posted an empty object to the localhost analytical baseline endpoint. Runtime isolation checked the absence of the evaluation module and path, and compared the selected responses to configured secret values without printing them. The role audit used `docker compose exec -T db sh -ec 'psql -X -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"'` with privilege and superuser predicates.

## Remaining limitations and Git status

Phase 6 browser validation was credential-free. The prior Phase 5B live result remains the live regression evidence. The accessible chart table and tested keyboard paths do not constitute a complete assistive-technology or accessibility certification. The aggregate comparison depends on source periods, and bounded report pages can omit evidence outside the retrieved scope.

The repository has no initial commit and the index is empty. The application changes, tests, report, and screenshots are in the working tree. Nothing was staged, committed, pushed, published, or subjected to a repository visibility change.
