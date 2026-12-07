# Investigation engine

Phase 4 adds investigations on top of the Phase 3 financial services. The application presents the deterministic baseline, a programmed investigation demo, and an optionally configured live OpenAI mode. The demo selects domain tools using the objective and branches on actual tool results. The live controller receives the objective, scope and discovered schemas, chooses a tool or an investigation control action on each decision, and receives structured observations before choosing what to do next.

## Setup and operation

Upgrade an existing volume before starting the new backend. The bootstrap creates a dedicated schema owned by the migration role. The migration creates tables and narrowly scoped grants.

```bash
docker compose up --build --wait db
docker compose exec -T db sh /docker-entrypoint-initdb.d/10-enterprise-roles.sh
docker compose --profile data run --build --rm -T data migrate
docker compose up --build --wait
```

Open [Investigations](http://localhost:8085/investigations), choose the Margin Deterioration Investigation preset, and start it with no explicit date restriction to compare the two calendar years of the demo. Date restrictions are exclusive on the end. Enterprise Audit continues to run the existing analytical baseline.

The deterministic demo works without provider credentials. To enable live AI, configure `OPENAI_API_KEY` in the local environment and select a Responses API model through `INVESTIGATION_MODEL`. The default is `gpt-5-mini`. Provider requests have a configurable timeout and disable provider-side storage. Live mode stays labeled live on provider failures. The API returns a clear unavailable response with an absent key and sanitized failures for authentication or request errors.

## Runtime and boundaries

The backend launches one official MCP SDK stdio subprocess per investigation. It uses actual initialization, discovery, and invocation with structured envelopes. The child receives the bounded scope and active dataset fingerprint, network coordinates for PostgreSQL, and the `profit_reader` login. Each query uses a read-only repeatable-read transaction and an eight-second statement timeout. The fingerprint is verified before each operation. The child environment explicitly passes the reader credentials and omits provider and application-state credentials. MCP exposes a fixed catalog of 15 financial tools and no network listener.

Tools delegate to Phase 3 expense, procurement, margin, evidence, variance, and financial services. The comparison tools use explicitly scoped date windows. The targeted evidence and recovery tools accept finding IDs returned earlier in that subprocess. Attempts to reference arbitrary records or expand the reporting scope are rejected. Dataset metadata access uses a selected view, and the MCP reader has no investigation-state access. Runtime images contain no generator or evaluation code and retain no evaluation volume mount.

OpenAI receives the objective as untrusted input, bounded operational metadata, and typed financial observations. The controller sends allowlisted financial evidence fields and actual evidence identifiers. Provider text is never persisted as raw output. Hypothesis questions may use restricted language. Adjudication must link to a real finding from a successful result belonging to the current investigation. The server constructs authoritative financial statements from deterministic tool calculations. Source IDs, amounts and reported financial classifications are taken from validated tool results.

## Storage, limits and API

PostgreSQL stores investigation runs, an append-only event stream, bounded tool envelopes, and structured reports. Hypotheses and findings live inside report JSON, with evidence and calculation links back to tool executions. The app role may write only to the investigation tables granted for its lifecycle. The versioned API provides create, history, detail, cancellation, report export, capability discovery, SSE replay, and individual tool inspection.

Execution defaults are 12 decisions, 20 MCP calls, 10 seconds per MCP call, and 120 seconds per investigation. The MVP admits at most two simultaneous investigations, each issuing one MCP call at a time. The provider permits two retries on eligible transient errors, counts attempts against the request limit, and caps context and completion size. Optional input and output prices per million tokens enable estimated-cost preflight. The estimate is separate from actual billing. Unconfigured pricing yields an unavailable estimate. Timeouts, cancellation, tool failure, and budget exhaustion preserve partial evidence and explicit termination states when persistence is reachable.

This local MVP uses a single FastAPI worker and in-process tasks. Durable state is queryable after restart, and interrupted runs are marked failed. There is no background replay. The interface assumes a trusted local operator and loopback-bound service ports. Tool-result pages constrain evidence coverage. Modeled one-time recovery requires explicit assumptions and a discovered candidate with historical loss. Recurring estimates through the investigation tool require an independent recurrence basis outside Phase 4. Estimates remain separate from observed historical loss, outstanding exposure and policy variance.

See the [validation report](phase-4-validation.md) for the flagship findings and measured results.
