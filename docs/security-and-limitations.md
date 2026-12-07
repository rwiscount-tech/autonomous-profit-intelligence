# Security and limitations

## Safeguards

- PostgreSQL separates the schema owner, application role, and MCP reader. Analytical requests use read-only transactions. The application can persist investigation and remediation state. The MCP reader lacks financial source write permissions.
- MCP uses local stdio, typed tools, a scoped reader environment, operation allowlists, evidence references, and bounded execution. Untrusted free text is kept out of the structured model evidence projection. Controlled model mocks exercise application-enforced checks.
- Verification reloads financial records and validates citations, periods, amounts, entity scope, and financial classification. The calculation layer is shared with discovery. Unresolved exposure overlap is withheld from aggregate amounts.
- The evaluation manifest mount is restricted to evaluation tooling. The frontend receives only sanitized aggregate results. Actual local environment files remain outside the publication inventory. The default demonstration runs credential-free.
- Remediation checks transition and version server-side. Confirmation is explicit, approval history persists, and repeated simulation requests return a single result. No external action is executed.

## Limitations

- The enterprise and its transactions are synthetic. The accounting rules cover supported expense, procurement, and margin patterns, and the schema has no independent cash reversal ledger or real supplier recovery evidence.
- Local approval represents a demonstration actor. The project has no enterprise identity integration or production authorization deployment. Actual realized benefits are unavailable.
- Live validation consists of a small number of authorized observations. Tool selection, provider latency, and inference cost can vary. Compare the deterministic and live modes within equivalent scopes.
- The demo binds published frontend and API ports to loopback. PostgreSQL remains on the Compose network. Production deployment and security certification are outside the evaluation scope.
- A reused test database can require refreshed PostgreSQL planner statistics for the procurement query. The documented Phase 7B rerun recovered after `ANALYZE` on the dedicated test database.
- The reported patched backend Docker Scout scan found zero critical or high findings under that severity filter. It covered the local image package inventory at the time. See [Phase 7 security results](phase-7-validation.md#security-approval-and-reliability) and [Phase 7B runtime checks](phase-7b-validation.md#regression-and-presentation).
