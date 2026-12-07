# Autonomous Profit Intelligence Engine

Autonomous Profit Intelligence Engine helps financial leaders investigate profitability deterioration, verify transaction-level evidence, and decide which corrective actions are worth pursuing. It is a functioning proof of concept built around Meridian Retail Group, a fictional retailer with synthetic financial data.

![Executive Overview showing FY 2024 net sales, contribution profit, and the contribution variance bridge](docs/screenshots/01-executive-overview.png)

## Executive demonstration results

| Observation | Measured result |
|---|---:|
| FY 2024 net sales | $2,000,152,352.92 |
| FY 2024 contribution profit and margin | $812,437,663.78 · 40.62% |
| Operating scale | 1,500 locations · 800 vendors · 10,000 products |
| Financial and operational data | 426,631 facts over 24 months |
| Analyzed year-over-year contribution decline | $45,683,087.38 |
| Verified economic exposures in the demonstration portfolio | 32 |
| Historical cash exposure | $7,203.25 |
| Outstanding payment exposure | $16,177.84 |
| Observed policy variance | $45,845.34 |
| One measured live investigation | 13.56 s · $0.00301225 estimated inference cost |
| Independent synthetic confirmation | 30/30 genuine events verified to the cent. No positives among 30 benign or six ambiguous cases |
| Automated release checks | 67 backend and 20 frontend tests passed |

The exposure classifications are separate decision inputs. Modeled benefits depend on explicit assumptions, and actual realized benefit is unavailable in this demonstration. [Dataset and baseline](docs/phase-3-validation.md) · [Verified portfolio](docs/phase-5-validation.md) · [Live investigation](docs/phase-5b-validation.md) · [Independent confirmation](docs/phase-7b-validation.md)

## Business applications

| Team | Decisions supported |
|---|---|
| Finance and accounts payable | Review duplicate settlements and service charges, reconcile payments and invoice credits, and separate legitimate installment activity from historical cash and outstanding exposure. |
| Procurement | Compare billed prices with effective contracts, authorized exceptions, and volume tiers, then assess whether a disputed outstanding payment can be prevented. |
| Commercial operations | Review promotional permissions, discount stacking, returns and refunds, and fulfillment costs alongside contribution performance. |
| Management | Prioritize verified opportunities, compare conditional scenarios, approve a proposed action, and inspect a persistent decision and simulation history. |

## Flagship investigation

> Investigate why contribution profitability declined disproportionately to revenue in 2024. Identify the underlying financial drivers, distinguish legitimate business changes from avoidable inefficiencies, and prioritize management actions supported by financial evidence.

In the demonstration, net sales fell about **0.72%** and contribution profit fell about **5.32%**. The reconciled bridge attributes **$40.03 million** of adverse movement to gross cost of goods sold. The bridge describes accounting movements. Establishing avoidable loss, causation, or recoverability requires additional evidence.

An executive can start with the bridge, inspect supporting and contradictory records from an investigation, and send a candidate to independent source reconstruction. Repeated discoveries reconcile to the same economic exposure. A verified opportunity can be modeled with assumptions, submitted for explicit approval, and simulated with an auditable history.

The measured live run used three OpenAI requests and three successful MCP calls. All 30 cited records were checked against PostgreSQL. The credential-free flagship browser run used eight MCP calls and zero model requests. These runs selected different evidence paths. [Live run](docs/phase-5b-validation.md) · [Credential-free browser trace](docs/phase-6-validation.md)

## Application views

[Enterprise Audit](docs/screenshots/02-enterprise-audit.png) · [Investigation in progress](docs/screenshots/03-investigation-activity.png) · [Completed report](docs/screenshots/04-investigation-report.png) · [Opportunity portfolio](docs/screenshots/05-opportunity-portfolio.png) · [Scenario modeling](docs/screenshots/06-opportunity-scenario.png) · [Remediation history](docs/screenshots/07-remediation-history.png) · [System & Evaluation](docs/screenshots/10-phase7b-confirmation.png)

## Quick start

Install Docker Engine with the Compose v2 plugin, or Docker Desktop with Compose. From the repository root in Bash or WSL2:

```bash
cp -n .env.example .env
export OPENAI_API_KEY=
docker compose up --build --wait db
docker compose --profile data run --build --rm -T data migrate
docker compose --profile data run --rm -T data generate --profile demo --seed 482391 --start 2023-01-01 --months 24
docker compose up --build --wait
```

Open [Executive Overview](http://localhost:8085/overview) and choose **Investigate margin decline → Deterministic Investigation Demo → Start investigation**. A freshly generated portfolio starts empty. Verify a supported candidate to populate it. The FastAPI reference is at [localhost:8086/docs](http://localhost:8086/docs). See the [local setup guide](docs/local-development.md) for health checks, test commands, optional live configuration, and shutdown that preserves the data volume.

## How it works

The React and TypeScript interface uses FastAPI for analytics and workflow APIs. PostgreSQL stores financial facts and application state. Deterministic analytics perform financial calculations. The official MCP SDK exposes typed analytical tools through a scoped, read-only local subprocess. The credential-free mode uses a programmed tool-selection policy, and the optional live mode uses a configured OpenAI model to choose among allowed operations. Persisted SSE events show observed activity.

Verification reloads scoped PostgreSQL records and reconstructs the calculation using shared financial arithmetic. It checks evidence references, classified amounts, and economic identity before reconciliation. The portfolio excludes ambiguous overlap from totals. Versioned local approval is required before an idempotent simulation. [Architecture](docs/architecture.md) · [Security and limitations](docs/security-and-limitations.md)

## Evaluation

The original and alternate synthetic datasets each matched 30 labeled genuine events. Phase 7 then exposed two unsupported cash verifications and a procurement line-coverage defect. Both defects were fixed and the historical results were preserved, including two frozen expense-label discrepancies caused by omitted credits. On a separately frozen confirmation seed, all 32 accepted findings traced to PostgreSQL and replayed unchanged, with zero duplicate economic keys and $0.00 aggregate error. These figures measure the labeled synthetic population. [Evaluation chronology and reproducibility](docs/evaluation.md)

## Documentation

- [60–90 second executive demo and extended workflow](docs/executive-demo.md)
- [Local quick start, health checks, and tests](docs/local-development.md)
- [Architecture and trust boundaries](docs/architecture.md)
- [Screenshot gallery](docs/screenshots.md)
- [Synthetic data and deterministic analytics](docs/synthetic-data.md) · [Analytical baseline](docs/analytical-baseline.md)
- [Investigation engine](docs/investigation-engine.md) · [Security and limitations](docs/security-and-limitations.md)
- [Evaluation methodology](docs/evaluation-methodology.md) · [Final confirmation](docs/phase-7b-validation.md)
- [Release preparation and publication inventory](docs/phase-8-validation.md)
