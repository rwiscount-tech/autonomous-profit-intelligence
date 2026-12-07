# Phase 4 validation

## Implementation

Phase 4 preserves the Phase 3 deterministic baseline and adds two separately labeled investigation modes. The deterministic investigation demo interprets objective keywords and follows a programmed policy that branches on analytical results. Live mode passes the objective, authorized scope, MCP catalog and selected observations to the configured OpenAI model. The orchestrator executes one validated action per decision. Tool results inform subsequent requests. A provider failure preserves the live execution label.

The backend launches an official MCP **1.26.0** stdio subprocess and uses the official OpenAI Python SDK **2.26.0** for Responses. There is no MCP network listener. GPT-5 mini supports Responses, function calling and Structured Outputs. This application uses function schemas with server-side validation and builds its own typed report. [OpenAI model documentation](https://developers.openai.com/api/docs/models/gpt-5-mini)

Phase 4 added `backend/app/investigations/`, migration `0005_investigation.py`, `backend/tests/test_investigations.py`, `frontend/src/investigations.tsx`, its regression tests, and `docs/investigation-engine.md`. It integrated the investigation router, startup recovery, provider configuration, role bootstrap, Phase 3 overview adapter, navigation and styles. Phase 4B adds this closeout report.

### Tool catalog

| Domain | Actual tools |
| --- | --- |
| Enterprise | `get_enterprise_overview`, `analyze_enterprise_financial_variance` |
| Expense | `detect_expense_anomalies`, `compare_invoice_records`, `analyze_payment_allocations`, `analyze_recurring_expenses` |
| Procurement | `detect_procurement_anomalies`, `analyze_purchase_price_variance`, `compare_invoice_to_contract`, `analyze_volume_discount_compliance` |
| Margin | `analyze_margin_variance`, `analyze_promotion_performance`, `analyze_fulfillment_cost_variance` |
| Evidence and scenarios | `retrieve_supporting_evidence`, `calculate_financial_impact` |

Runs progress from created through planning, investigating, evaluating, and synthesizing, then reach completed, completed with limitations, failed, cancelled, or budget exhausted. PostgreSQL stores bounded tool envelopes, report JSON and sequenced events. Reconnecting to SSE with the last event ID resumes after that ID. Startup marks interrupted work failed. Tasks run in a single backend worker.

The `/api/v1/investigations` collection provides POST creation and paginated GET history. Additional routes are GET `/capabilities`, `/{id}`, `/{id}/report`, `/{id}/events`, `/{id}/tools/{tool_id}`, and POST `/{id}/cancel`. The browser provides editable presets, mode selection, a streamed timeline, result inspection and persisted reports.

Revision `0005` gives the app role scoped access to investigation state. The reader role uses source SELECT grants and the fingerprint view, with no investigation-state access. The stdio child receives the authorized context and PostgreSQL reader connection settings. The normal runtime has no generator, evaluation package or manifest mount.

Report numbers come from deterministic tool envelopes and server-rendered comparisons. Tool-result IDs resolve within the current investigation. Scoped adapters reject fabricated finding IDs and out-of-range requests. Overlapping economic events are excluded conservatively from aggregate totals. Cash loss, outstanding payments, fixed-unit policy variance and scenario estimates are presented separately. Supported findings remain pending independent verification.

### Provider configuration and limits

The running backend had a local key configured, model `gpt-5-mini` and a 25-second provider request timeout. Compose propagates settings from the local environment, and Git excludes `.env`. Pricing was unset. The report can calculate an illustrative token-rate estimate separately from provider billing.

Defaults are 12 decision steps, 20 tools, 120 seconds overall and 10 seconds per tool. The controller executes tools sequentially, with up to two active investigations. Provider SDK retries are disabled. The application allows two transient retries, counts attempts toward a 12-request limit, checks a 60,000-token cumulative threshold before each request, and bounds each completion to 1,800 tokens. Pricing, when configured, enables an estimated $1 preflight. Per-run retry counts and failed-call token billing are unavailable from persisted usage.

## Credential-free comparison

The verified Phase 4 flagship used eight real MCP calls in 5.56 seconds. It calculated a **$14,481,682.31 revenue decline** and a **$45,683,087.38 contribution decline**. Its recorded gross COGS effect was **−$40,033,374.16**. The programmed controller followed with a purchasing bridge, targeted compliance and promotion evidence. Its retrieved candidate amounts were $1,191.87 historical loss, $342.72 outstanding payment and $42,100.08 observed policy variance. It used zero model requests and tokens.

The Phase 3 baseline remains the full-domain deterministic comparator. Its previously scored precision and recall were 100% on the supported cases of two labeled synthetic datasets. Those results describe the labeled populations. Investigation runs have different coverage and do not establish comparative detection accuracy.

## Actual live OpenAI execution

All three objectives were submitted unmodified through the investigation API in `live_ai` mode with the default scope and budgets. No model output was replayed and the deterministic baseline was not run inside these investigations. The underlying demo period was January 2023 through December 2024.

| Run | Persisted investigation ID | Objective |
| --- | --- | --- |
| A | `c9b588da-6aec-4911-965b-303fb7dabe6d` | Investigate why contribution profitability declined disproportionately to revenue in 2024. Identify the underlying financial drivers, distinguish legitimate business changes from avoidable inefficiencies, and prioritize management actions supported by financial evidence. |
| B | `f90c2f37-064b-4f7b-ba73-2862c6f10ba8` | Investigate supplier pricing compliance across the enterprise. Identify material contractual pricing discrepancies, distinguish authorized price changes from unsupported overcharges, and quantify historical paid exposure and outstanding payment exposure separately. |

### Flagship trace

A called `analyze_margin_variance` and then `analyze_purchase_price_variance`, both with 2023 as the previous window and 2024 as the current window. Both tools returned calculations. The second selection followed delivery of the margin bridge and tested supplier pricing as an explanation for its gross COGS driver. The trace establishes this order and the information available to the model. The selected calls and hypothesis events do not reveal private reasoning or establish causality.

The report reproduced the $14,481,682.31 net-sales decline, $45,683,087.38 contribution decline and $40,033,374.16 adverse gross COGS effect. The procurement bridge separated $43,643,453.04 of authorized rate effects from $2,851.44 of unexplained billed-rate effects. The bridges cover different populations, so these amounts do not provide a direct accounting tie. A reached the wall-clock limit before gathering source-level evidence for the proposed pricing and contribution hypotheses. Both ended as insufficient evidence. A reported no supported candidate exposures or estimated opportunities.

### Supplier trace

B selected `detect_procurement_anomalies` over the full reporting window with offset zero and limit eight, without any vendor IDs. It retrieved eight supported candidates. It then proposed a pricing hypothesis, attempted `retrieve_supporting_evidence`, and attempted `analyze_purchase_price_variance`. Both follow-ups failed scope, input or result validation. The application intentionally discards rejected tool arguments, so the trace cannot identify which condition failed. The report supported the pricing hypothesis from the first result and separated **$1,191.87** in historical cash loss from **$1,693.46** in outstanding payment exposure. B reached the cumulative token threshold before collecting contradictory comparison evidence or finishing the requested authorized-rate analysis.

### Cross-domain trace

C (`b7b187fe-8f41-462c-b8a1-604e6fdd763d`) first called `get_enterprise_overview` for the full period. An initial `analyze_enterprise_financial_variance` call and another overview call returned validation errors. C then successfully called `analyze_enterprise_financial_variance` with explicit, nonoverlapping 2023 and 2024 windows, followed by `analyze_purchase_price_variance` with the same windows. This shows a successful follow-up after a failed variance call and reuse of the confirmed comparison windows. The rejected argument values were discarded. The exact reason for rejection is unknown.

The report reproduced the reconciled revenue and contribution changes and retained two calculation sets. The contribution, pricing and settlement hypotheses all ended as insufficient evidence. The decision limit arrived before source-level expense, procurement compliance or promotional opportunity analysis. C reported no supported candidate exposures or estimated opportunities.

### Usage and termination

| Run | Termination | Duration | Model requests | MCP calls / errors | Input tokens | Output tokens | Total tokens | Illustrative USD |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A | Wall-clock limit | 120.181 s | 9 | 2 / 0 | 34,032 | 6,321 | 40,353 | $0.02115 |
| B | Provider request or token limit | 78.768 s | 9 | 3 / 2 | 55,178 | 5,169 | 60,347 | $0.02413 |
| C | Decision step limit | 113.005 s | 12 | 5 / 2 | 57,529 | 7,903 | 65,432 | $0.03019 |

All three persisted as `budget_exhausted` with partial reports. A consumed its 120-second wall budget plus cleanup time. B crossed the 60,000-token threshold on its last returned response. C used all 12 decisions and crossed the token threshold on its last response. This threshold is checked before requests and can be crossed by the final response. No execution limits changed. Retry counts were not separately persisted. The illustrative estimates apply published standard rates of $0.25 per million input tokens and $2.00 per million output tokens to recorded usage, without cache discounts or unreported usage. Runtime estimates were null because pricing was unset. These figures are not billing statements. [OpenAI model pricing](https://developers.openai.com/api/docs/models/gpt-5-mini)

### Evidence and security checks

An independent read-only audit compared final report findings with their cited persisted tool results, checked finding date scopes, reunited exposure identities before aggregating classified totals, and recomputed narrative revenue and contribution differences. A and C each matched two calculation sets. B matched eight findings and 37 distinct existing enterprise source records. A and C contained no individual source-record findings. No live execution recorded a rejection for a fabricated source or calculation reference, and no unsupported numerical claim appeared in the final reports. Four live tool calls did return generic validation errors. The earlier fabricated-reference rejection was a controlled provider-transport test.

The configured provider credential was absent from sampled HTTP responses, the captured live tool/event/report artifacts, the sampled persisted tables, and backend logs. Two active MCP child environments used the reader role and contained no provider key. The normal backend had no generator or evaluation modules or manifest path. PostgreSQL permission tests denied enterprise writes for both runtime roles and denied investigation-state reads for the MCP reader. No live data was sent to the evaluator.

Chromium verified the live availability indicator and mode selection, the editable objective, reopening B from history, replaying its SSE timeline, and inspecting a real tool result and model usage. The three live submissions used the HTTP API. A separate browser submission verified the credential-free demonstration path. Browser validation therefore covered the live report experience and the shared submission control through the demo.

Compared with the full deterministic baseline, the live investigations were objective-selective, took longer, and produced narrower candidate evidence before reaching limits. The programmed flagship completed its expected follow-ups in the same data. These live runs demonstrate model-selected MCP actions and some responsive follow-up. They leave substantial portions of the executive objectives unresolved and provide no evidence of superior detection accuracy.

## Regression and closeout

- **48 backend tests passed**, including PostgreSQL permission checks. The existing Starlette HTTPX deprecation warning remains.
- **10 frontend tests passed.** TypeScript compilation and Vite production build passed.
- The Phase 3 baseline reran in **1,678.154 ms** and returned 32 candidates with the same exposure totals as the prior baseline. The original **426,631** business records revalidated with fingerprint `b69545e60b7db249fccd523f74fa5c65161b08c9201023774bcd3ed5d760ff85`.
- No implementation, provider configuration, source records, or baseline algorithms were changed during closeout. Git remains on `main` with no staged files, commits or remotes. Nothing was published.

### Docker commands

The Windows Docker CLI ran from WSL. Live execution submitted the objectives to the local API, streamed each event endpoint to completion, and read each persisted report and tool execution. The Docker validation commands were:

```bash
docker.exe compose exec -T backend python -c "<safe configuration presence check>"
docker.exe compose --profile data run --rm -T -e POSTGRES_DB=profit_intelligence_phase2_test --entrypoint python data -m pytest -q -p no:cacheprovider --tb=short
docker.exe compose exec -T frontend npm test
docker.exe compose exec -T frontend npm run build
docker.exe compose --profile data run --rm -T data validate > .phase4/4b-dataset.json
docker.exe compose exec -T backend python -m app.analytics.cli </dev/null > .phase4/4b-baseline.json
docker.exe compose exec -T backend python - "<credential and runtime isolation checks supplied on stdin>"
docker.exe compose logs --no-color backend | docker.exe compose exec -T backend python -c 'import sys; from app.config import Settings; assert Settings().openai_api_key.get_secret_value() not in sys.stdin.read(); print("Credential absent from backend logs")'
docker.exe run --rm -i --network container:autonomous-profit-intelligence-frontend-1 -w /tmp/browser-check mcr.microsoft.com/playwright:v1.58.2-noble sh -ec 'npm install --no-save --no-package-lock playwright@1.58.2 >&2; exec node -'
```

The financial audit used `docker.exe compose exec -T backend python -c "$script"` with the audit program from `.phase4/4b-audit.py` and the three captured results on stdin. Chromium received its smoke script on stdin.

**Acceptance.** Actual inference, real model-selected MCP calls, traceable evidence, deterministic financial production, execution labels, tests, dataset integrity, and the standalone report were verified. Full live objective completion remains open because all three sessions produced partial reports. A and C lack candidate-level supporting evidence, and B lacks the requested contradictory comparison evidence. Phase 4B is therefore a partial validation of the live-investigation workflow.

## Phase 4C follow-up

The original Phase 4B partial runs remain documented above. The final Phase 4C revision completed the margin flagship twice in under 11 seconds and the supplier objective in under 5 seconds. The cross-domain run passed its evidence gates in under 12 seconds and retained a completed-with-limitations status for two tool errors. The follow-up report records every attempt, source evidence checks, inference usage, and browser validation. [Phase 4C optimization report](phase-4c-optimization.md)
