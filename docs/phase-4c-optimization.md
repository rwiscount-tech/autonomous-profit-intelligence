# Phase 4C live investigation optimization

## Phase 4B diagnosis

The three persisted Phase 4B traces contain 30 provider requests and 10 MCP invocations. Six other actions were recorded as distinct hypothesis proposals. Request telemetry had no per-response accounting, so the remaining 14 requests cannot be reliably separated into hypothesis resolution, finish attempts, rejected/repeated actions, in-flight cancellation, or retries. The original controller selected exactly one function per response and made hypothesis proposal, adjudication and finish compete with evidence collection. Every request carried the complete MCP function schemas. An equivalent pre-change catalog measurement was 22,766 serialized bytes. This is a schema measurement, not a measured provider token breakdown for historical turns.

A consumed 120.181 seconds after nine requests and two successful variance tools. B crossed 60,000 recorded tokens after nine requests and three tools. C used all 12 decisions and five tools, including two validation errors. Historical traces do not contain per-request provider latency, reasoning tokens, retry counts or raw failed arguments. They establish the stopping limits and tool outcomes, with incomplete attribution of the time and token costs. The rejected historical comparison arguments were intentionally discarded. The adapter demonstrably rejected a single explicit window, and C subsequently succeeded with two explicit windows. Whether that was the exact historical error remains unconfirmed.

## Changes

- `backend/app/investigations/planning.py` defines a compact structured decision with up to three independent operations and objective-specific evidence gates.
- `orchestrator.py` executes selected tools through the same official MCP client, allows independent calls in a batch to overlap, and requires finding references from earlier batches. Routine hypotheses, evidence checks, and report amounts are handled deterministically. The model still selects the operations and arguments. The live path runs no hidden deterministic baseline.
- `provider.py` sends a compact catalog and bounded recent observations. The prompt includes successful/failed operation results, deterministic calculations, evidence identifiers, and positively identified contradictory references. Full tool results are still persisted. The exact configured `gpt-5-mini` alias uses supported low reasoning effort. Other model identifiers retain their provider defaults. The comparison against Phase 4B combines reasoning and orchestration changes, so it cannot isolate reasoning effort's individual effect. [OpenAI reasoning controls](https://developers.openai.com/api/docs/guides/reasoning)
- `mcp_server.py` runs blocking read-only adapter work in threads, preserving MCP protocol validation, per-call read-only transactions, and size restrictions. Comparison guidance specifies default windows or a complete explicit pair, and the server returns a safe actionable error for the one-window case. Source financial logic and the deterministic baseline remain in place.
- `contracts.py` adds decision, retry, reasoning-token, provider-time, tool-time and synthesis-time metadata with backwards-compatible defaults. Events report per-request latency, status, input/output/reasoning tokens, context/schema sizes and tool envelope sizes. Provider payloads, credentials and private reasoning are excluded.
- Tests cover structured batches, explicit comparison windows, and classification gates. Existing Docker and PostgreSQL permissions apply. Run captures under `.phase4c/` are Git- and Docker-context-excluded.

The 120-second execution limit, 12 model request/decision ceilings, 20 MCP calls, 10-second tool timeout, 25-second provider timeout, 60,000-token pre-request threshold, 1,800-token per-response cap, and two transient retry ceiling remain. Up to three selected tools can now execute in parallel per investigation. Provider work yields to a 10-second deterministic synthesis reserve near the deadline. Multi-call batches are clipped to the remaining invocation budget. Pricing uses the configured rates when set, or standard uncached rates for the exact GPT-5 mini alias when both rates are unset. This estimates usage and does not establish the billing amount. [OpenAI model pricing](https://developers.openai.com/api/docs/models/gpt-5-mini)

The margin objective requires a reconciled margin and purchasing bridge, supported margin candidates and contradictory margin evidence. The supplier objective requires scoped screening and pricing-term evidence, distinct observed exposure classifications, and contradictory evidence. The cross-domain objective requires supported material and contradictory findings in expense, procurement and margin. Completion remains scope-bounded and candidate-level. A missing domain, tool response, or comparison prevents full coverage. No financial source records, financial formulas, Phase 3 acceptance metrics or investigation permissions changed.

## Live validation results

The first implementation reduced inference latency but sometimes spent calls on unsupported argument shapes or generic bridges. Typed argument fields and balanced first pages improved coverage, although some runs still revisited completed comparisons. The final revision selects the tool menu from **current evidence gaps**. That menu can change after every response. The provider still chooses the batch, periods and other arguments, and MCP still validates and executes the calls. Mixed first pages include available legitimate comparisons with supported candidates. An explicitly requested status remains authoritative.

| Objective | Phase 4B elapsed / requests / MCP | Final elapsed / requests / MCP | Final assessment |
| --- | --- | --- | --- |
| A. Margin deterioration | 120.18 s / 9 / 2 | 10.04 s / 3 / 3 | Completed in Chromium |
| A. Independent repeat | — | 9.64 s / 2 / 4 | Completed through API |
| B. Supplier compliance | 78.77 s / 9 / 3 | 4.96 s / 1 / 1 | Completed |
| C. Cross-domain executive review | 113.01 s / 12 / 5 | 11.82 s / 4 / 6 | Evidence gates passed. Persisted as completed with limitations after two failed calls. |

All final runs had zero recorded retries. Reasoning tokens are included in output tokens. Provider duration measures request time. Summed MCP time can include concurrently overlapping operations. Remaining wall time includes MCP startup, database persistence, and event and controller overhead. Report synthesis took 0.24–0.58 ms across the final runs. In the flagship repeat, all three bridge calls started before the first finished. The batch elapsed 1.65 seconds from first start to last completion. This confirms overlap. It does not measure a controlled serial speedup. The final typed schema payload was 4,308–4,488 bytes, compared with the 22,766-byte pre-change catalog measurement. A small sample and successive architectural changes prevent a statistical latency claim or isolation of the reasoning setting's individual effect.

| Attempt | Investigation ID | Status / termination | Wall s | Provider s | MCP success / error | Decisions / requests | Input / output / reasoning tokens | Estimated USD |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| initial-A | `a806e6ee-130e-4824-8e05-5bd1f6ba2bf5` | budget_exhausted / decision_step_limit | 36.55 | 29.94 | 12 / 5 | 12 / 12 | 55,552 / 3,455 / 2,112 | 0.020798 |
| initial-B | `2e139684-295e-4f05-9bec-d1bd72257084` | completed_with_limitations / objective_evidence_incomplete | 31.80 | 26.24 | 6 / 11 | 9 / 9 | 16,457 / 2,642 / 1,152 | 0.009398 |
| initial-C | `b8d854b3-6a2f-494c-b9d5-ee174e56a188` | completed_with_limitations / objective_evidence_incomplete | 37.41 | 27.41 | 16 / 2 | 10 / 10 | 46,915 / 2,799 / 1,600 | 0.017327 |
| typed-A | `93c91b97-ac3f-4728-99fd-66c7ede5dd19` | budget_exhausted / decision_step_limit | 28.45 | 24.19 | 6 / 0 | 12 / 12 | 48,669 / 2,677 / 1,472 | 0.017521 |
| typed-B | `ca8dcd20-5018-4c7e-b8e5-cd3365524ca5` | completed_with_limitations / tool_limitations | 9.28 | 5.83 | 3 / 1 | 2 / 2 | 3,527 / 571 / 320 | 0.002024 |
| typed-C | `97afa166-ff5f-4e84-8bce-ab453a6539ab` | budget_exhausted / decision_step_limit | 35.63 | 30.28 | 11 / 3 | 12 / 12 | 55,309 / 3,207 / 1,728 | 0.020241 |
| A | `6a359ebe-0ee9-4dc6-b427-2442c9e9a448` | completed / evidence_collection_ended | 10.04 | 6.84 | 3 / 0 | 3 / 3 | 5,262 / 702 / 320 | 0.002720 |
| A-repeat | `4280b4c0-c45b-4b4a-a28c-b502f82174b5` | completed / evidence_collection_ended | 9.64 | 5.36 | 4 / 0 | 2 / 2 | 3,785 / 629 / 256 | 0.002204 |
| B | `851a99ab-6fb1-4296-9b05-1d6bd165c682` | completed / evidence_collection_ended | 4.96 | 2.05 | 1 / 0 | 1 / 1 | 1,522 / 161 / 64 | 0.000702 |
| C | `e7a13cf0-e455-4ae5-a86e-878aedfc947f` | completed_with_limitations / tool_limitations | 11.82 | 7.98 | 4 / 2 | 4 / 4 | 10,829 / 845 / 320 | 0.004397 |

### Recorded MCP sequences

Events are listed by persisted completion order. Calls within a batch can complete in a different order from selection.

- **initial-A** · analyze_margin_variance → analyze_enterprise_financial_variance → analyze_purchase_price_variance (error) → detect_expense_anomalies → detect_procurement_anomalies → analyze_purchase_price_variance (error) → analyze_enterprise_financial_variance → retrieve_supporting_evidence → retrieve_supporting_evidence → retrieve_supporting_evidence → detect_expense_anomalies → detect_procurement_anomalies → detect_expense_anomalies → analyze_margin_variance (error) → analyze_margin_variance → analyze_purchase_price_variance (error) → analyze_margin_variance (error)
- **initial-B** · analyze_purchase_price_variance (error) → compare_invoice_to_contract (error) → get_enterprise_overview (error) → compare_invoice_to_contract (error) → get_enterprise_overview → analyze_purchase_price_variance (error) → detect_procurement_anomalies (error) → compare_invoice_to_contract (error) → detect_procurement_anomalies (error) → get_enterprise_overview (error) → analyze_purchase_price_variance (error) → analyze_purchase_price_variance (error) → compare_invoice_to_contract → retrieve_supporting_evidence → retrieve_supporting_evidence → retrieve_supporting_evidence → compare_invoice_to_contract
- **initial-C** · get_enterprise_overview → detect_expense_anomalies → analyze_promotion_performance → analyze_purchase_price_variance → analyze_payment_allocations → analyze_purchase_price_variance (error) → analyze_recurring_expenses → retrieve_supporting_evidence → retrieve_supporting_evidence → analyze_purchase_price_variance (error) → detect_procurement_anomalies → retrieve_supporting_evidence → retrieve_supporting_evidence → analyze_enterprise_financial_variance → analyze_purchase_price_variance → detect_expense_anomalies → detect_procurement_anomalies → analyze_promotion_performance
- **typed-A** · analyze_enterprise_financial_variance → analyze_margin_variance → analyze_purchase_price_variance → detect_procurement_anomalies → detect_procurement_anomalies → detect_procurement_anomalies
- **typed-B** · get_enterprise_overview → analyze_purchase_price_variance (error) → analyze_volume_discount_compliance → detect_procurement_anomalies
- **typed-C** · get_enterprise_overview → analyze_enterprise_financial_variance (error) → analyze_margin_variance (error) → detect_expense_anomalies → detect_procurement_anomalies → analyze_margin_variance → retrieve_supporting_evidence → retrieve_supporting_evidence → analyze_margin_variance → detect_expense_anomalies → detect_procurement_anomalies → detect_expense_anomalies → detect_procurement_anomalies → analyze_enterprise_financial_variance (error)
- **A** · analyze_margin_variance → analyze_purchase_price_variance → analyze_promotion_performance
- **A-repeat** · analyze_purchase_price_variance → analyze_margin_variance → analyze_enterprise_financial_variance → analyze_promotion_performance
- **B** · detect_procurement_anomalies
- **C** · detect_expense_anomalies → analyze_promotion_performance (error) → detect_procurement_anomalies (error) → detect_procurement_anomalies → retrieve_supporting_evidence → analyze_promotion_performance

### Representative evidence and follow-up

- **A and A-repeat** reproduced the **$45,683,087.38 contribution decline**, of which **$40,033,374.16** was the adverse gross COGS bridge effect. The browser trace selected a purchasing bridge after the margin bridge, then selected promotion performance to address the remaining evidence gap. Both reports separately found **$36,985.47** in observed promotion policy variance and included legitimate margin comparison evidence. The report kept the gross COGS effect in the variance bridge.
- **B** selected scoped procurement screening without supplier hints. Applicable terms and a legitimate comparison were returned in the same bounded page. The report separated **$1,191.87 historical loss** and **$1,115.33 outstanding exposure**. This page differs from Phase 4B's eight-supported-finding page because it includes contradictory evidence.
- **C** began with an expense probe, then selected promotion and procurement as a parallel batch. After two errors, it returned to the missing domains and collected supported and legitimate evidence across all three. The report kept **$4,883.87 historical loss**, **$10,843.73 outstanding exposure**, and **$36,985.47 observed policy variance** separate. Tool errors remain visible. No recovery forecast was reported.

Independent checks matched report findings and calculations to persisted MCP envelopes, recomputed classified non-overlapping totals and narrative deltas, and looked up the cited PostgreSQL source IDs. The four final reports cited 35, 35, 38 and 97 distinct source IDs respectively. Financial source records remained read-only. No unsupported financial numbers were observed in the checked reports.

## Regression, security and closeout

- **51 backend tests and 10 frontend tests passed**. TypeScript compilation and production build passed. The existing Starlette HTTPX deprecation warning remains.
- The original 426,631 facts and fingerprint `b69545e60b7db249fccd523f74fa5c65161b08c9201023774bcd3ed5d760ff85` revalidated. The Phase 3 baseline retained 32 supported candidates and its original classified exposures. No source data or baseline code changed.
- The final credential-free flagship completed eight MCP calls in 3.92 seconds with zero model requests. A separate cancellation check persisted the cancelled state.
- Chromium submitted the live flagship through the Investigations page and verified SSE tool and hypothesis events, result inspection, report, displayed model usage, and reopening persistent history. Earlier Chromium attempts were also captured.
- Sampled MCP process environments contained the PostgreSQL reader role and no OpenAI key. The normal backend had no generator, evaluator, or manifest. Sampled HTTP responses, all captured reports/events, and backend logs passed credential checks. PostgreSQL permissions passed the existing source-write denial tests. Git excludes `.env` and local captures.
- The four final runs met the objective evidence gates, with a disclosed tool limitation in C. This remains validation on a synthetic demo with bounded source coverage and a small sample. The exact cause of historical Phase 4B rejected arguments remains unknown. No Phase 5 work was performed. No files were staged, committed, pushed or published.

### Commands executed

```bash
docker.exe compose up --build --wait backend
docker.exe compose --profile data build data
docker.exe compose --profile data run --rm -T -e POSTGRES_DB=profit_intelligence_phase2_test --entrypoint python data -m pytest -q -p no:cacheprovider --tb=short
docker.exe compose exec -T frontend npm test
docker.exe compose exec -T frontend npm run build
docker.exe compose --profile data run --rm -T data validate > .phase4c/dataset.json
docker.exe compose exec -T backend python -m app.analytics.cli </dev/null > .phase4c/baseline.json
docker.exe run --rm -i --network container:autonomous-profit-intelligence-frontend-1 -w /tmp/browser-check mcr.microsoft.com/playwright:v1.58.2-noble sh -ec 'npm install --no-save --no-package-lock playwright@1.58.2 >&2; exec node -' < .phase4c/browser.js
python3 .phase4c/run.py
python3 .phase4c/run.py A-repeat ''
```

Runtime isolation and audit scripts used `docker.exe compose exec -T backend python -` and `docker.exe compose exec -T backend python -c "$script"`. The live captures used local HTTP with persisted SSE and envelope retrieval. The log scanner piped `docker.exe compose logs --no-color backend` into an in-container Python check that compared against the configured credential without printing it.
