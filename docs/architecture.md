# Architecture

The application runs as a Docker Compose frontend, backend, and PostgreSQL database. The evaluation tooling runs on demand. The OpenAI API is used only in optional live investigations.

```mermaid
flowchart LR
  User["Executive reviewer"] --> UI["React and TypeScript"]
  UI -->|"Local API via Vite proxy"| API["FastAPI"]
  API -->|"Persisted SSE, findings and workflow state"| UI
  API --> A["Deterministic analytics"]
  API --> I["Bounded investigation manager"]
  I <-->|"Optional live tool selection"| O["OpenAI API"]
  I <-->|"Official MCP SDK over stdio"| M["Scoped MCP subprocess"]
  M -->|"Shared analytical code"| A
  M -->|"Reader role"| DB[("PostgreSQL")]
  A -->|"Read-only financial queries"| DB
  API --> V["Evidence reconstruction and portfolio"]
  V -->|"Scoped source reads and application-state writes"| DB
  API --> S["Scenarios, approval and simulation"]
  S -->|"Application-state writes"| DB
  API -. "Captured observations" .-> E["Offline scorer"]
  G["Isolated evaluation manifests"] --> E
```

## Responsibilities

- **Deterministic discovery.** Enterprise Audit executes bounded financial screens for expense, procurement, and margin. Comparison queries build contribution and purchase-price bridges. Candidates contain evidence references and classified amounts.
- **Programmed investigation.** A natural-language objective selects a programmed plan and domain-specific tools. Real tools query enterprise records and persist findings without an external model request.
- **Live AI investigation.** The configured OpenAI model selects actions from a dynamically offered set. The manager validates typed arguments, scope, prior finding references, and decision, tool, and wall-clock budgets. The MCP subprocess uses dedicated read-only PostgreSQL credentials over private stdio. SSE streams recorded execution events and supports replay. Reports assemble persisted outputs and financial claims deterministically.
- **Independent verification.** The verifier reloads source records in scope, considers contradictory evidence, reconstructs inputs, and compares amounts and classification with the candidate. Discovery and verification share established financial arithmetic. Source reconstruction is independent of the original candidate's evidence payload.
- **Opportunity and decision state.** Economic identifiers and dataset fingerprint underpin deduplication. Unresolved overlaps stay outside portfolio totals. Scenarios require explicit assumptions. Better or worse modeled outcomes can be approved in a versioned local workflow. Confirmed simulations are idempotent, including concurrent repeats.
- **Evaluation.** Runtime captures flow to a separate offline scorer. Only the scorer sees labels. The web interface receives aggregate results, and the runtime images exclude manifests and case artifacts.

See [investigation engine](investigation-engine.md), [analytical baseline](analytical-baseline.md), and [financial verification](phase-5-validation.md).
